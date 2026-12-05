# Copyright 2024
# Directory: yt-agentic-rag/app/main.py

"""
FastAPI application for Agentic RAG (Retrieval-Augmented Generation) backend.

This application provides:
- Traditional RAG endpoints for question answering (/answer)
- Agentic RAG endpoints with tool calling (/agent)
- Document seeding for the knowledge base (/seed)
- Health checks and API documentation

The key difference between /answer and /agent:
- /answer: Retrieve context → Generate answer (RAG only)
- /agent: Retrieve context → Reason → Execute tools → Generate answer (Agentic RAG)
"""

import logging
import asyncio
import hashlib
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse, Response, JSONResponse

from .config.settings import get_settings
from .config.database import db
from .schemas.requests import SeedRequest, AnswerRequest, AgentRequest
from .schemas.responses import (
    SeedResponse, 
    AnswerResponse, 
    AgentResponse,
    HealthResponse, 
    AgentDebugInfo,
    ToolCallInfo, 
    ToolResultInfo
)
from .schemas.responses import PendingToolActionInfo
from .services.rag import rag_service
from .agents.orchestrator import agent_service
from .agents.tools.registry import tool_registry
from .agents.tools.executor import ToolExecutionError, tool_executor
from .services.auth import authenticated_user, optional_authenticated_user
from .services.google_oauth import (
    create_google_oauth_flow,
    get_credentials_from_authorization_code,
    revoke_google_credentials,
    store_google_credentials_for_user,
)
from .services.secret_encryption import (
    decrypt_secret,
    encrypt_secret,
    validate_encryption_key,
)
from .data.default_documents import DEFAULT_DOCUMENTS
from .schemas.tool_schemas import TOOL_DEFINITIONS

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events for startup and shutdown."""
    # Startup
    logger.info("Starting Agentic RAG API application")
    
    try:
        # Initialize database connection
        await db.connect()
        
        # Check database schema
        await db.initialize_schema()
        
        logger.info("Application startup completed successfully")
        
    except Exception as e:
        logger.error(f"Application startup failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down Agentic RAG API application")
    await db.disconnect()


# Create FastAPI application
app = FastAPI(
    title="Agentic RAG AI Backend",
    description="""
A production-ready FastAPI backend demonstrating **Agentic RAG** - combining 
Retrieval-Augmented Generation with autonomous tool-calling capabilities.

## Features
- **RAG Pipeline**: Vector similarity search with Supabase pgvector
- **Agent Tools**: Google Calendar scheduling, Email sending
- **Multi-AI Provider**: OpenAI & Anthropic support
- **Citation-based answers**: Source tracking for all responses

## Key Endpoints
- `POST /answer` - Traditional RAG (retrieve + answer)
- `POST /agent` - Agentic RAG (retrieve + reason + act + answer)
- `GET /tools` - List available agent tools

## What's the difference?
- `/answer`: Good for Q&A - retrieves context and generates answers
- `/agent`: Good for actions - can schedule meetings, send emails, AND answer questions
    """,
    version="2.0.0",
    lifespan=lifespan
)

# Configure CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # NextJS default
        "http://localhost:3001",  # Alternative port
        "https://yt-agentic-rag.vercel.app",  # Production frontend
        "*"  # Allow all for development (restrict in production)
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for the chat interface
app.mount("/static", StaticFiles(directory="static"), name="static")


# ============================================================================
# General Endpoints
# ============================================================================

@app.get("/chat", tags=["General"])
async def chat_interface():
    """Serve the chat interface HTML page."""
    return FileResponse("static/chat.html")


@app.get("/marketplace", tags=["Tool Marketplace"])
async def marketplace_interface():
    """Serve the authenticated tool marketplace."""
    return FileResponse("static/marketplace.html")


@app.get("/auth/config", tags=["Authentication"])
async def public_auth_config():
    """Expose only the public Supabase URL and anon key needed by the browser."""
    return {
        "supabase_url": settings.supabase_url,
        "supabase_anon_key": settings.supabase_anon_key,
    }


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    """Handle favicon requests to prevent 404 errors."""
    return Response(status_code=204)  # No Content


@app.get("/", tags=["General"])
async def root():
    """Send users to the sign-in and integration page."""
    return RedirectResponse("/marketplace", status_code=303)


@app.get("/greet/{name}", tags=["General"])
async def greet(name: str):
    """
    Greet endpoint that returns a personalized greeting.
    
    Args:
        name: Name of the person to greet
        
    Returns:
        Personalized greeting message
    """
    return {"message": f"Hello, {name}! Welcome to Agentic RAG!"}


# ============================================================================
# Health & Status Endpoints
# ============================================================================

@app.get("/healthz", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Health check endpoint with database connectivity test.
    
    Returns:
        Health status and database connection state
    """
    try:
        db_healthy = await db.health_check()
        
        return HealthResponse(
            status="ok" if db_healthy else "degraded",
            database_connected=db_healthy
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Service unavailable: {str(e)}"
        )


# ============================================================================
# Knowledge Base Endpoints
# ============================================================================

@app.get("/documents", tags=["Knowledge Base"])
async def get_documents():
    """
    Get the default documents used for seeding the knowledge base.
    
    Returns:
        List of default documents with chunk_id, source, and text
    """
    return {"documents": DEFAULT_DOCUMENTS}


@app.post("/seed", response_model=SeedResponse, tags=["Knowledge Base"])
async def seed_documents(request: SeedRequest = SeedRequest()):
    """
    Seed the knowledge base with documents.
    
    If no documents are provided, seeds with default policy/FAQ/scheduling documents.
    Documents are chunked, embedded, and stored in the vector database.
    
    Args:
        request: Optional list of documents to seed
        
    Returns:
        Number of chunks successfully inserted
    """
    try:
        logger.info("Starting document seeding process")
        
        # Convert request documents to the format expected by RAG service
        documents = None
        if request.docs:
            documents = [
                {
                    'chunk_id': doc.chunk_id,
                    'source': doc.source,
                    'text': doc.text
                }
                for doc in request.docs
            ]
        
        # Process documents through RAG pipeline
        inserted_count = await rag_service.seed_documents(documents)
        
        logger.info(f"Seeding completed: {inserted_count} chunks inserted")
        
        return SeedResponse(inserted=inserted_count)
        
    except Exception as e:
        logger.error(f"Seeding failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to seed documents: {str(e)}"
        )


# ============================================================================
# RAG Endpoints (Traditional)
# ============================================================================

@app.post("/answer", response_model=AnswerResponse, tags=["RAG"])
async def answer_question(request: AnswerRequest):
    """
    Answer a question using traditional RAG (no tool calling).
    
    Pipeline:
    1. Embed the query
    2. Vector similarity search to find relevant chunks
    3. Generate answer using LLM with context
    4. Return answer with citations
    
    Use this endpoint for pure Q&A without actions.
    For actions (scheduling, email), use /agent instead.
    
    Args:
        request: Query and optional top_k parameter
        
    Returns:
        Generated answer with citations and debug info
    """
    try:
        logger.info(f"Processing RAG query: '{request.query[:100]}...'")
        
        result = await rag_service.answer_query(
            query=request.query,
            top_k=request.top_k
        )
        
        response = AnswerResponse(
            text=result['text'],
            citations=result['citations'],
            debug={
                'top_doc_ids': result['debug']['top_doc_ids'],
                'latency_ms': result['debug']['latency_ms']
            }
        )
        
        logger.info(f"RAG query processed in {result['debug']['latency_ms']}ms")
        
        return response
        
    except Exception as e:
        logger.error(f"RAG query processing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process query: {str(e)}"
        )


# ============================================================================
# Agent Endpoints (Agentic RAG with Tools)
# ============================================================================

@app.get("/tools", tags=["Agent"])
async def list_tools():
    """
    List all available agent tools.
    
    Returns:
        List of tools with name and description
    """
    return {
        "tools": [
            {
                "name": t["function"]["name"],
                "description": t["function"]["description"],
                "parameters": t["function"]["parameters"]
            }
            for t in TOOL_DEFINITIONS
        ]
    }


@app.get("/tools/catalog", tags=["Tool Marketplace"])
async def tool_catalog():
    """List supported integrations without exposing user connection data."""
    catalog = await db.list_integration_catalog()
    platform_tool_names = [
        tool_name
        for tool_name in tool_registry.list_tools()
        if (
            tool_registry.get_registration(tool_name) or {}
        ).get("integration_id") == "platform"
    ]
    return {
        "integrations": [
            {
                **integration,
                "tool_names": (
                    platform_tool_names
                    if integration["id"] == "platform"
                    else integration["tool_names"]
                ),
                "status": "available" if integration["implemented"] else "planned",
            }
            for integration in catalog
        ]
    }


@app.get("/tools/connected", tags=["Tool Marketplace"])
async def connected_integrations(user_id: str = Depends(authenticated_user)):
    """List only the authenticated user's connected integrations."""
    return {"integrations": await db.list_user_integrations(user_id)}


@app.get("/tools/available", tags=["Tool Marketplace"])
async def available_tools(user_id: str = Depends(authenticated_user)):
    """Return tool schemas authorized for the current authenticated user."""
    return {"tools": await tool_registry.get_available_tools(user_id)}


@app.post("/integrations/google/connect", tags=["Tool Marketplace"])
async def connect_google(user_id: str = Depends(authenticated_user)):
    """Start Google OAuth and bind its one-time state to this user."""
    required_settings = {
        "GOOGLE_OAUTH_CLIENT_ID": settings.google_oauth_client_id,
        "GOOGLE_OAUTH_CLIENT_SECRET": settings.google_oauth_client_secret,
        "GOOGLE_OAUTH_REDIRECT_URI": settings.google_oauth_redirect_uri,
    }
    missing_settings = [
        name for name, value in required_settings.items() if not value.strip()
    ]
    if missing_settings:
        detail = (
            "Google OAuth is not configured. Set: "
            + ", ".join(missing_settings)
            + "."
        )
        logger.error("%s", detail)
        raise HTTPException(status_code=503, detail=detail)

    try:
        validate_encryption_key()
    except RuntimeError as exc:
        logger.error("Google OAuth setup failed: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        flow_state = secrets.token_urlsafe(32)
        flow = create_google_oauth_flow(state=flow_state)
        authorization_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        if not flow.code_verifier:
            raise RuntimeError("Google OAuth did not generate a PKCE verifier.")
        state_hash = hashlib.sha256(flow_state.encode("utf-8")).hexdigest()
        expires_at = (
            datetime.now(timezone.utc) + timedelta(minutes=10)
        ).isoformat()
        await db.create_oauth_state(
            state_hash,
            user_id,
            expires_at,
            encrypt_secret(flow.code_verifier),
        )
    except Exception as exc:
        logger.error("Google OAuth setup failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Could not start Google OAuth. Check the OAuth client and callback configuration.",
        ) from exc
    return {"authorization_url": authorization_url}


@app.get("/integrations/google/callback", tags=["Tool Marketplace"])
async def google_oauth_callback(
    state: str,
    code: str = "",
    error: str = "",
):
    """Complete Google OAuth using a short-lived, single-use state token."""
    state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
    oauth_state = await db.consume_oauth_state(state_hash)
    if not oauth_state:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state.")
    user_id = oauth_state["user_id"]
    if error:
        raise HTTPException(status_code=400, detail="Google authorization was denied.")
    if not code:
        raise HTTPException(
            status_code=400, detail="Google did not return an authorization code."
        )
    try:
        code_verifier = decrypt_secret(oauth_state["encrypted_code_verifier"])
    except RuntimeError as exc:
        logger.error("Stored Google OAuth PKCE verifier could not be decrypted.")
        raise HTTPException(
            status_code=503,
            detail=(
                "Google authorization state could not be restored. Start a new "
                "connection and keep the same INTEGRATION_ENCRYPTION_KEY."
            ),
        ) from exc
    try:
        credentials = await asyncio.to_thread(
            get_credentials_from_authorization_code, code, state, code_verifier
        )
    except Exception as exc:
        provider_error = getattr(exc, "error", None)
        if provider_error not in {"invalid_grant", "invalid_client"}:
            provider_error = "unknown"
        provider_status = getattr(exc, "status_code", None)
        if (
            not isinstance(provider_status, int)
            or provider_status < 400
            or provider_status > 599
        ):
            provider_status = "unknown"
        logger.error(
            "Google OAuth token exchange failed: exception=%s provider_error=%s "
            "provider_status=%s",
            type(exc).__name__,
            provider_error,
            provider_status,
        )
        if provider_error == "invalid_grant":
            detail = (
                "Google rejected this authorization code (invalid_grant). Start a "
                "new connection and verify the redirect URI and OAuth client "
                "credentials."
            )
        elif provider_error == "invalid_client":
            detail = (
                "Google rejected the OAuth client credentials. Verify the client "
                "ID and secret belong to the same Web application client."
            )
        else:
            detail = (
                "Could not exchange Google's authorization code. Start a new "
                "connection and check the OAuth configuration."
            )
        raise HTTPException(status_code=400, detail=detail) from exc

    try:
        await store_google_credentials_for_user(credentials, user_id)
    except Exception as exc:
        logger.error(
            "Google OAuth succeeded but credentials could not be stored: %s",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "Google authorization succeeded, but credentials could not be "
                "stored. Check database and encryption configuration."
            ),
        ) from exc
    return RedirectResponse("/marketplace?google=connected", status_code=303)


@app.post("/integrations/google/disconnect", tags=["Tool Marketplace"])
async def disconnect_google(user_id: str = Depends(authenticated_user)):
    """Revoke and remove only the authenticated user's Google credentials."""
    connection = await db.get_user_integration(user_id, "google")
    provider_revocation = "not_connected"
    if connection:
        try:
            await asyncio.to_thread(
                revoke_google_credentials,
                connection["encrypted_credentials"],
            )
            provider_revocation = "revoked"
        except Exception as exc:
            logger.error("Google token revocation failed: %s", type(exc).__name__)
            provider_revocation = "failed"
    await db.delete_user_integration(user_id, "google")
    return {
        "status": "disconnected",
        "integration_id": "google",
        "provider_revocation": provider_revocation,
    }


@app.post("/tools/{tool_id}/enable", tags=["Tool Marketplace"])
async def enable_tool(
    tool_id: str,
    user_id: str = Depends(authenticated_user),
):
    registration = tool_registry.get_registration(tool_id)
    if registration is None:
        raise HTTPException(status_code=404, detail="Unknown tool.")
    if registration["integration_id"] != "platform":
        connection = await db.get_user_integration(
            user_id, registration["integration_id"]
        )
        if not connection or connection.get("status") != "connected":
            raise HTTPException(
                status_code=409,
                detail="Connect the required integration before enabling this tool.",
            )
        missing_scopes = set(registration["required_scopes"]) - set(
            connection.get("scopes") or []
        )
        if missing_scopes:
            raise HTTPException(
                status_code=409,
                detail="The connected integration has not granted all required permissions.",
            )
    await db.set_tool_enabled(user_id, tool_id, True)
    return {"tool_name": tool_id, "enabled": True}


@app.post("/tools/{tool_id}/disable", tags=["Tool Marketplace"])
async def disable_tool(
    tool_id: str,
    user_id: str = Depends(authenticated_user),
):
    if tool_registry.get_registration(tool_id) is None:
        raise HTTPException(status_code=404, detail="Unknown tool.")
    await db.set_tool_enabled(user_id, tool_id, False)
    return {"tool_name": tool_id, "enabled": False}


@app.get("/tools/executions", tags=["Tool Marketplace"])
async def tool_executions(
    limit: int = Query(default=50, ge=1, le=100),
    user_id: str = Depends(authenticated_user),
):
    """Return metadata-only execution history for the authenticated user."""
    return {"executions": await db.list_tool_executions(user_id, limit)}


@app.post("/tools/confirm/{confirmation_id}", tags=["Tool Marketplace"])
async def confirm_tool_action(
    confirmation_id: str,
    user_id: str = Depends(authenticated_user),
):
    """Execute a pending action once, only for the user it was created for."""
    try:
        result = await tool_executor.confirm_pending_action(user_id, confirmation_id)
    except ToolExecutionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return result


@app.post("/agent", response_model=AgentResponse, tags=["Agent"])
async def agent_query(
    request: AgentRequest,
    user_id: str = Depends(optional_authenticated_user),
):
    """
    Process a query using Agentic RAG (with tool calling).
    
    Pipeline:
    1. Retrieve relevant context from RAG
    2. Agent decides if tools are needed based on query + context
    3. Execute tools if necessary (calendar, email, etc.)
    4. Generate final response with citations and tool results
    
    This endpoint can:
    - Answer questions (like /answer)
    - Take actions (schedule meetings, send emails)
    - Use RAG context to inform tool parameters
    
    Example queries:
    - "What is your return policy?" → RAG answer
    - "Schedule a meeting with john@example.com for Tuesday at 2pm" → Tool call
    - "Schedule a standard consultation with John" → RAG (get duration) + Tool call
    
    Args:
        request: Query, optional chat history, and top_k
        
    Returns:
        Response with text, tool_calls, tool_results, citations, and debug info
    """
    try:
        logger.info("Processing agent query")
        
        # Convert chat_history from Pydantic models to dicts if provided
        chat_history = None
        if request.chat_history:
            chat_history = [
                {"role": msg.role, "content": msg.content}
                for msg in request.chat_history
            ]
        
        result = await agent_service.process_query(
            query=request.query,
            chat_history=chat_history,
            user_id=user_id,
            top_k=request.top_k
        )
        
        # Build response with proper model instances
        response = AgentResponse(
            text=result['text'],
            tool_calls=[
                ToolCallInfo(**tc) for tc in result.get('tool_calls', [])
            ],
            tool_results=[
                ToolResultInfo(**tr) for tr in result.get('tool_results', [])
            ],
            pending_actions=[
                PendingToolActionInfo(**action)
                for action in result.get("pending_actions", [])
            ],
            citations=result.get('citations', []),
            debug=AgentDebugInfo(**result['debug'])
        )
        
        logger.info(
            f"Agent query processed in {result['debug']['latency_ms']}ms, "
            f"tools called: {result['debug'].get('tools_called', [])}"
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Agent query processing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process agent query: {str(e)}"
        )


# ============================================================================
# Error Handlers
# ============================================================================

@app.exception_handler(404)
async def not_found_handler(request, exc):
    """Handle 404 errors with helpful information."""
    return JSONResponse(
        status_code=404,
        content={
            "error": "Not Found",
            "detail": "The requested endpoint does not exist",
            "available_endpoints": [
                "/", "/healthz", "/seed", "/answer", "/agent", "/tools", "/docs"
            ]
        }
    )


@app.exception_handler(500)
async def internal_error_handler(request, exc):
    """Handle 500 errors."""
    logger.error(f"Internal server error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "detail": "An unexpected error occurred. Please check the logs."
        }
    )


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
