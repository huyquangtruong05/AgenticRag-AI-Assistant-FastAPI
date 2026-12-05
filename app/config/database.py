# Copyright 2024
# Directory: yt-agentic-rag/app/config/database.py

"""
Database connection and schema management using Supabase SDK.
Handles Supabase Postgres with pgvector extension for RAG operations.
"""

import logging
import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from supabase import create_client, Client
from .settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class Database:
    """Supabase database operations manager for RAG functionality."""
    
    def __init__(self):
        """Initialize Supabase client."""
        self.supabase: Optional[Client] = None
        self._admin_client: Optional[Client] = None
    
    async def connect(self) -> None:
        """Initialize Supabase clients."""
        try:
            # Regular client with anon key (for future frontend compatibility)
            self.supabase = create_client(
                settings.supabase_url,
                settings.supabase_anon_key
            )
            
            # Admin client with service role key (for backend operations)
            self._admin_client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key
            )
            
            logger.info("Supabase clients initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize Supabase clients: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close Supabase connections (cleanup if needed)."""
        # Supabase clients don't need explicit disconnection
        logger.info("Supabase clients cleaned up")
    
    def get_client(self, admin: bool = True) -> Client:
        """
        Get Supabase client instance.
        
        Args:
            admin: If True, returns admin client with service role key.
                   If False, returns regular client with anon key.
        """
        if not self.supabase or not self._admin_client:
            raise RuntimeError("Database not connected. Call connect() first.")
        
        return self._admin_client if admin else self.supabase

    async def authenticate_access_token(self, access_token: str) -> str:
        """Validate a Supabase access token and return its trusted user ID."""
        client = self.get_client(admin=False)

        def verify_token() -> str:
            response = client.auth.get_user(access_token)
            user = getattr(response, "user", None)
            user_id = getattr(user, "id", None)
            if not user_id:
                raise ValueError("Access token has no authenticated user.")
            return str(user_id)

        return await asyncio.to_thread(verify_token)

    async def list_integration_catalog(self) -> List[Dict[str, Any]]:
        result = self.get_client().table("integration_catalog").select("*").order(
            "display_name"
        ).execute()
        return result.data or []

    async def list_user_integrations(self, user_id: str) -> List[Dict[str, Any]]:
        result = (
            self.get_client()
            .table("user_integrations")
            .select("integration_id,status,scopes,account_email,created_at,updated_at")
            .eq("user_id", user_id)
            .execute()
        )
        return result.data or []

    async def get_user_integration(
        self, user_id: str, integration_id: str
    ) -> Optional[Dict[str, Any]]:
        result = (
            self.get_client()
            .table("user_integrations")
            .select("*")
            .eq("user_id", user_id)
            .eq("integration_id", integration_id)
            .limit(1)
            .execute()
        )
        return result.data[0] if result.data else None

    async def upsert_user_integration(
        self, integration: Dict[str, Any]
    ) -> Dict[str, Any]:
        integration = {
            **integration,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        result = (
            self.get_client()
            .table("user_integrations")
            .upsert(integration, on_conflict="user_id,integration_id")
            .select("*")
            .execute()
        )
        if not result.data:
            raise RuntimeError("Integration connection was not saved.")
        return result.data[0]

    async def delete_user_integration(
        self, user_id: str, integration_id: str
    ) -> None:
        (
            self.get_client()
            .table("user_integrations")
            .delete()
            .eq("user_id", user_id)
            .eq("integration_id", integration_id)
            .execute()
        )

    async def list_user_tool_settings(self, user_id: str) -> List[Dict[str, Any]]:
        result = (
            self.get_client()
            .table("user_tool_settings")
            .select("tool_name,enabled")
            .eq("user_id", user_id)
            .execute()
        )
        return result.data or []

    async def is_tool_enabled(self, user_id: str, tool_name: str) -> bool:
        result = (
            self.get_client()
            .table("user_tool_settings")
            .select("enabled")
            .eq("user_id", user_id)
            .eq("tool_name", tool_name)
            .limit(1)
            .execute()
        )
        return bool(result.data and result.data[0].get("enabled") is True)

    async def set_tool_enabled(
        self, user_id: str, tool_name: str, enabled: bool
    ) -> None:
        self.get_client().table("user_tool_settings").upsert(
            {
                "user_id": user_id,
                "tool_name": tool_name,
                "enabled": enabled,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="user_id,tool_name",
        ).execute()

    async def create_oauth_state(
        self,
        state_hash: str,
        user_id: str,
        expires_at: str,
        encrypted_code_verifier: str,
    ) -> None:
        self.get_client().table("oauth_states").insert(
            {
                "state_hash": state_hash,
                "user_id": user_id,
                "expires_at": expires_at,
                "encrypted_code_verifier": encrypted_code_verifier,
            }
        ).execute()

    async def consume_oauth_state(
        self, state_hash: str
    ) -> Optional[Dict[str, str]]:
        result = self.get_client().rpc(
            "consume_google_oauth_state_with_verifier",
            {"p_state_hash": state_hash},
        ).execute()
        rows = result.data or []
        if not rows or not rows[0].get("encrypted_code_verifier"):
            return None
        return {
            "user_id": str(rows[0]["user_id"]),
            "encrypted_code_verifier": rows[0]["encrypted_code_verifier"],
        }

    async def create_pending_action(
        self,
        user_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
        arguments_hash: str,
        expires_at: str,
    ) -> Dict[str, Any]:
        result = (
            self.get_client()
            .table("pending_tool_actions")
            .insert({
                "user_id": user_id,
                "tool_name": tool_name,
                "arguments": arguments,
                "arguments_hash": arguments_hash,
                "expires_at": expires_at,
            })
            .select("id,expires_at")
            .execute()
        )
        if not result.data:
            raise RuntimeError("Could not create the pending confirmation.")
        return {"id": result.data[0]["id"], "expires_at": result.data[0]["expires_at"]}

    async def claim_pending_action(
        self, user_id: str, confirmation_id: str
    ) -> Optional[Dict[str, Any]]:
        result = self.get_client().rpc(
            "claim_pending_tool_action",
            {"p_user_id": user_id, "p_action_id": confirmation_id},
        ).execute()
        rows = result.data or []
        return rows[0] if rows else None

    async def finish_pending_action(
        self, user_id: str, confirmation_id: str, status: str
    ) -> None:
        result = (
            self.get_client()
            .table("pending_tool_actions")
            .update({"status": status})
            .eq("id", confirmation_id)
            .eq("user_id", user_id)
            .eq("status", "executing")
            .execute()
        )
        if not result.data:
            raise RuntimeError("Pending action status could not be updated.")

    async def consume_tool_rate_limit(self, user_id: str, limit: int) -> bool:
        result = self.get_client().rpc(
            "consume_tool_rate_limit",
            {"p_user_id": user_id, "p_limit": limit},
        ).execute()
        return result.data is True or result.data == [True]

    async def start_tool_execution(
        self, user_id: str, tool_name: str, integration_id: str
    ) -> str:
        result = (
            self.get_client()
            .table("tool_executions")
            .insert({
                "user_id": user_id,
                "tool_name": tool_name,
                "integration_id": integration_id,
                "status": "started",
            })
            .select("id")
            .execute()
        )
        if not result.data:
            raise RuntimeError("Tool execution audit record could not be created.")
        return str(result.data[0]["id"])

    async def finish_tool_execution(
        self,
        user_id: str,
        execution_id: str,
        status: str,
        duration_ms: int,
        error_code: Optional[str],
    ) -> None:
        result = (
            self.get_client()
            .table("tool_executions")
            .update(
                {
                    "status": status,
                    "duration_ms": duration_ms,
                    "error_code": error_code,
                }
            )
            .eq("id", execution_id)
            .eq("user_id", user_id)
            .select("id")
            .execute()
        )
        if not result.data:
            raise RuntimeError("Tool execution audit record could not be updated.")

    async def list_tool_executions(
        self, user_id: str, limit: int = 100
    ) -> List[Dict[str, Any]]:
        result = (
            self.get_client()
            .table("tool_executions")
            .select("id,tool_name,integration_id,status,duration_ms,error_code,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return result.data or []
    
    async def initialize_schema(self) -> None:
        """
        Verify the RAG and per-user tool schema and service-role permissions.
        
        Note: The actual schema setup must be done manually in Supabase.
        Run the SQL setup and STEP 8 in sql/init_supabase.sql in your Supabase SQL Editor.
        """
        try:
            client = self.get_client(admin=True)
            required_tables = {
                "rag_chunks": "id",
                "integration_catalog": "id",
                "user_integrations": "integration_id",
                "user_tool_settings": "tool_name",
                "oauth_states": "state_hash,encrypted_code_verifier",
                "pending_tool_actions": "id",
                "tool_executions": "id",
            }
            for table, column in required_tables.items():
                client.table(table).select(column).limit(1).execute()
            client.rpc("get_chunk_stats").execute()
        except Exception as exc:
            logger.error(
                "Supabase schema or service-role permissions are incomplete: %s",
                exc,
            )
            raise RuntimeError(
                "Supabase schema or service-role permissions are incomplete. "
                "Apply the schema setup and STEP 8 from sql/init_supabase.sql, "
                "then restart the application."
            ) from exc

        logger.info("RAG and per-user tool database schema is ready")
    
    async def upsert_chunks(self, chunks: List[Dict[str, Any]]) -> int:
        """
        Upsert document chunks into the database using Supabase SDK.
        
        Args:
            chunks: List of chunk dictionaries with keys: chunk_id, source, text, embedding
            
        Returns:
            Number of chunks inserted
        """
        if not chunks:
            return 0
        
        try:
            client = self.get_client(admin=True)
            
            # Prepare data for Supabase
            chunk_data = []
            for chunk in chunks:
                chunk_data.append({
                    'chunk_id': chunk['chunk_id'],
                    'source': chunk['source'],
                    'text': chunk['text'],
                    'embedding': chunk['embedding']  # Supabase handles vector serialization
                })
            
            # Use upsert with on_conflict parameter
            result = client.table('rag_chunks').upsert(
                chunk_data,
                on_conflict='chunk_id'
            ).execute()
            
            inserted_count = len(result.data) if result.data else 0
            logger.info(f"Upserted {inserted_count} chunks to database")
            return inserted_count
            
        except Exception as e:
            logger.error(f"Failed to upsert chunks: {e}")
            raise
    
    async def vector_search(self, query_embedding: List[float], top_k: int = 6) -> List[Dict[str, Any]]:
        """
        Perform vector similarity search using Supabase SDK.
        
        Args:
            query_embedding: Query vector embedding
            top_k: Number of results to return
            
        Returns:
            List of matching chunks with similarity scores
        """
        try:
            client = self.get_client(admin=True)
            
            # Use RPC call for vector similarity search
            # This requires creating a PostgreSQL function in Supabase
            result = client.rpc('match_chunks', {
                'query_embedding': query_embedding,
                'match_count': top_k
            }).execute()
            
            if result.data:
                logger.info(f"Vector search returned {len(result.data)} results")
                return result.data
            else:
                # Fallback: if RPC function doesn't exist, use regular query
                # This won't have vector similarity but will work for basic testing
                logger.info("Using fallback query (match_chunks RPC function not available)")
                result = client.table('rag_chunks').select('*').limit(top_k).execute()
                
                # Add mock similarity scores for fallback
                if result.data:
                    for i, chunk in enumerate(result.data):
                        chunk['similarity'] = 1.0 - (i * 0.1)  # Mock decreasing similarity
                
                return result.data or []
                
        except Exception as e:
            logger.error(f"Vector search failed: {e}")
            return []
    
    async def health_check(self) -> bool:
        """Check Supabase connection health."""
        try:
            client = self.get_client(admin=True)
            
            # Simple query to test connection
            result = client.table('rag_chunks').select('id').limit(1).execute()
            
            return True  # If no exception, connection is healthy
            
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False


# Global database instance
db = Database()