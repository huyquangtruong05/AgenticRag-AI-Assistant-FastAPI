# 🤖 Agentic RAG AI Backend

A FastAPI application that combines **Retrieval-Augmented Generation (RAG)** with an autonomous agent, tool calling, Gmail, and Google Calendar integrations.

This version documents the changes made to the original project during local setup:

- **Groq** is used for chat completion, agent reasoning, and tool calling.
- **OpenAI Embeddings** are still used by the current embedding service. The LLM has been moved to Groq, but the embedding migration is not complete.
- **Google OAuth 2.0** is used to access a personal Google account. Service Account authentication and Domain-Wide Delegation are no longer used by the Gmail and Calendar tools.
- A browser-based chat interface is available at `/chat`.
- A Supabase-authenticated integration marketplace is available at `/marketplace`.

> **Important:** The project can be run locally, but this README does not claim that every external integration or production deployment has been independently verified. Follow the verification steps below and check the API responses before relying on an action such as sending an email or creating a calendar event.

---

## ✨ Features

| Feature | Description |
|---|---|
| Vector Search | Retrieve relevant document chunks from Supabase/pgvector |
| RAG Q&A | Answer questions using retrieved knowledge-base context |
| Agent Reasoning Loop | Decide whether to answer or execute a tool |
| Tool Calling | Invoke registered Python tools |
| Gmail | Send email through Gmail API using Google OAuth 2.0 |
| Google Calendar | Create calendar events and request Google Meet conferencing details |
| User-scoped tools | Supabase-authenticated discovery, per-user OAuth connections, and direct execution of requested Gmail/Calendar actions |
| Multi-turn Chat | Pass chat history to the agent for context-aware follow-up questions |
| Web Chat UI | Chat with the agent at `/chat` |
| Tool Marketplace | Sign in, connect Google, and enable or disable tools at `/marketplace` |

### User-scoped tool foundation (Priority 1)

The backend derives tool identity from a verified Supabase Auth bearer token. At `/marketplace`, users enter their own email and receive a passwordless sign-in link; the app creates its internal identity on first verification, so users do not need a Supabase dashboard account or app password. A submitted `user_id` is not used to authorize tools. The dynamic registry includes a tool schema in Groq requests only when that user has a connected integration, the required OAuth scopes, and an enabled tool preference. Google credentials are encrypted with Fernet before storage and are never included in API responses or LLM context.

When a signed-in user requests an email or calendar event, the enabled Gmail/Calendar tool executes immediately without a second confirmation popup. The assistant reports the outcome returned by the tool. Developer-registered tools may still require a five-minute, single-use confirmation through `/tools/confirm/{confirmation_id}`. Supabase Auth provides the email verification link and an internal user ID; users sign in with their own email, not a Google password. The browser session is kept in session storage, and the chat refreshes expiring Supabase access tokens before authenticated requests.

The marketplace and tool authorization currently support Google Gmail/Calendar and developer-defined server-side tools. The catalog also shows planned providers. The custom HTTP API tool builder, OpenAPI import, and other provider OAuth flows remain future work; arbitrary user code is not accepted.

### Traditional RAG vs. Agentic RAG

**Traditional RAG**: `Query → Retrieve → Answer`

**Agentic RAG**: `Query → Retrieve → Reason → Decide → Act → Answer`

The agent can now:
1. **Retrieve** relevant context from your knowledge base
2. **Reason** about whether the context is relevant to the action
3. **Decide** if tools need to be called
4. **Act** by executing tools (schedule meetings, send emails)
5. **Answer** with citations and confirmation of actions taken

---

## 🧱 Current Architecture

```text
                         ┌──────────────────────────┐
                         │     FastAPI Backend      │
                         └────────────┬─────────────┘
                                      │
                         ┌────────────▼─────────────┐
                         │      Agent Orchestrator  │
                         │ User-scoped tool schemas │
                         └───────┬───────────┬──────┘
                                 │           │
                    ┌────────────▼───┐   ┌───▼────────────────┐
                    │    Groq LLM    │   │ Tool Executor      │
                    │ Chat + Tools   │   │ + Dynamic Registry │
                    └────────────────┘   └───┬────────────┬───┘
                                      ┌──────▼─────┐ ┌────▼─────────┐
                                      │  Gmail Tool│ │ Calendar Tool│
                                      └──────┬─────┘ └────┬─────────┘
                                             └──────┬─────┘
                                      ┌────────────▼────────────┐
                                      │ User-bound encrypted OAuth│
                                      │ Supabase Auth + Postgres  │
                                      └──────────────────────────┘
                                                   │
                                      ┌────────────▼────────────┐
                                      │ Gmail API / Calendar API│
                                      └─────────────────────────┘

       RAG path:
       User Query → OpenAI Embedding → Supabase/pgvector → Retrieved Context
```

### AI providers

| Component | Current provider | Notes |
|---|---|---|
| Agent reasoning | Groq | Uses the OpenAI-compatible API endpoint |
| Chat completion | Groq | Uses the same configured Groq chat model |
| Embeddings | OpenAI | Still requires a valid OpenAI API key and available API quota |
| Vector storage/search | Supabase + pgvector | Existing vector schema is retained |
| Email | Gmail API + Google OAuth 2.0 | Uses the authenticated user's connected account |
| Calendar | Google Calendar API + Google OAuth 2.0 | Uses the authenticated user's primary calendar by default |

Document and query embeddings run locally with `intfloat/multilingual-e5-small`. The model returns 384-dimensional vectors; changing the embedding model requires rebuilding vectors and keeping the Supabase `rag_chunks` column and `match_chunks` function at the same dimension.

---

## 📁 Project Structure

The main files relevant to the current setup are:

```text
fastapi-agentic-rag/
│
├── app/
│   ├── agents/
│   │   ├── orchestrator.py          # Agent reasoning loop and provider selection
│   │   └── tools/
│   │       ├── base.py              # Base class for tools
│   │       ├── registry.py          # Developer registration and per-user discovery
│   │       ├── executor.py          # Central validation and user-scoped execution
│   │       ├── email_tool.py        # Gmail tool (Google OAuth 2.0)
│   │       └── calendar_tool.py     # Calendar tool (Google OAuth 2.0)
│   │
│   ├── services/
│   │   ├── rag.py                   # RAG pipeline
│   │   ├── embedding.py             # Local multilingual E5 embedding service
│   │   ├── chat.py                  # Chat completion service (Groq/OpenAI-compatible)
│   │   ├── chunker.py               # Text chunking utilities
│   │   └── google_oauth.py          # Per-user Google OAuth credentials/API clients
│   │
│   ├── schemas/                    # API request/response and tool schemas
│   ├── config/
│   │   ├── settings.py              # Environment variable settings
│   │   └── database.py              # Supabase connection and operations
│   ├── data/                        # Sample/static data
│   └── main.py                      # FastAPI routes and application setup
│
├── devtools/
│   ├── google_oauth_setup.py        # First-time Google OAuth browser authorization
│   ├── test_groq.py                # Direct Groq API connectivity test
│   ├── check_groq_config.py        # Checks Groq settings loaded from .env
│   ├── test_setup.py               # General setup test (if present in your checkout)
│   └── ...
│
├── credentials/                      # Legacy local setup only; runtime tokens are encrypted in Supabase
│
├── sql/
│   └── init_supabase.sql            # Supabase schema and pgvector setup
│
├── static/
│   ├── chat.html                    # Browser chat interface
│   └── marketplace.html             # Supabase sign-in and integration controls
│
├── main.py                          # Root Uvicorn entry point
├── requirements.txt
├── .env                             # Local secrets/configuration (not committed)
├── .env.example                     # Environment template (if maintained)
└── README.md
```

The exact contents may vary as the project evolves. Keep generated credentials and local secrets out of version control.

---

## 🚀 Setup Guide

### Prerequisites

- Python 3.10 or a compatible version supported by the installed dependencies.
- Git.
- A Supabase project with the required database schema.
- A Groq API key.
- A Google account and a Google Cloud project for Gmail/Calendar tools.

### Step 1: Clone and install

```bash
git clone https://github.com/huyquangtruong05/fastapi-agentic-rag.git
cd launch-agentic-rag

# Create a virtual environment
python -m venv venv

# Windows CMD
venv\Scripts\activate.bat

# Windows PowerShell
# .\venv\Scripts\Activate.ps1

# macOS/Linux
# source venv/bin/activate

# Install project dependencies
pip install -r requirements.txt

# Download the public local embedding model into the Docker build context
python -c "from huggingface_hub import snapshot_download; print(snapshot_download(repo_id='intfloat/multilingual-e5-small', local_dir='models/multilingual-e5-small'))"
```

Run project commands from the repository root (the directory containing `main.py`). This is important for imports such as `app.config.settings` and `app.services.google_oauth`.

### Step 2: Set up Supabase

1. Create a project at [Supabase](https://supabase.com/).
2. Open **Project Settings → API** and copy the project URL and keys used by this project. `SUPABASE_URL` must be the project base URL (for example, `https://<project-ref>.supabase.co`), without `/rest/v1` or `/auth/v1`.
3. Open **SQL Editor** in the Supabase dashboard.
4. Run the SQL in `sql/init_supabase.sql`.
5. Confirm that the vector table and match function referenced by `app/config/database.py` are present.

Keep the `service_role` key private. Do not expose it in frontend code or commit it to Git.

The local embedding model returns 384-dimensional vectors. For an existing
database that still uses OpenAI 1536-dimensional embeddings, back it up and
apply `sql/migrate_embeddings_to_e5_384.sql` once. The migration preserves
chunk text and metadata but replaces old vectors. After deploying the new code,
run `python -m devtools.reembed_existing_chunks` from the repository root to
regenerate vectors for every stored chunk, then create the IVFFlat index using
the statement at the end of the migration file. Do not run that migration on a
fresh database initialized from `sql/init_supabase.sql`.

#### 2.1 Create a Supabase Project

1. Go to [supabase.com](https://supabase.com) and sign in
2. Click **"New Project"**
3. Choose a name (e.g., `agentic-rag`)
4. Set a secure database password (save this!)
5. Select a region close to you
6. Click **"Create new project"** and wait for setup

#### 2.2 Get Your API Keys

1. In your project, go to **Settings** → **API**
2. Copy these values:
   - **Project URL** (e.g., `https://abc123.supabase.co`)
   - **anon public key** (starts with `eyJ...`)
   - **service_role key** (starts with `eyJ...`) - ⚠️ Keep this secret!

#### 2.3 Initialize the Database Schema

1. In Supabase, go to **SQL Editor**
2. Click **"New Query"**
3. Copy the contents of `sql/init_supabase.sql` and paste it
4. Click **"Run"** to execute

This creates:
- `rag_chunks` table for storing document embeddings
- `match_chunks` function for vector similarity search
- Required indexes for performance

---

### Step 3: Set up Groq (LLM and Tool Calling)

1. Create or sign in to a Groq account at [Groq Console](https://console.groq.com/).
2. Generate an API key.
3. Copy it into the `GROQ_API_KEY` variable in `.env`.
4. Choose a model that is currently available to your account and supports tool/function calling. The configuration used during this setup was:

```env
AI_PROVIDER=groq
GROQ_API_KEY=gsk_your_groq_api_key
GROQ_CHAT_MODEL=openai/gpt-oss-120b
```

The project uses the OpenAI Python SDK with Groq's OpenAI-compatible endpoint. The Groq client is configured with:

```python
openai.OpenAI(
    api_key=settings.groq_api_key,
    base_url="https://api.groq.com/openai/v1",
)
```

The Groq model ID and free-tier quotas can change. Check the [Groq model catalog](https://console.groq.com/docs/models) and your account's limits if a model is unavailable or a rate-limit error occurs.

#### 3.1 Test the Groq API directly

Create or use `devtools/test_groq.py`:

```python
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing from .env")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.groq.com/openai/v1",
)

response = client.chat.completions.create(
    model=os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b"),
    messages=[
        {"role": "user", "content": "Reply: Groq API is working!"}
    ],
    temperature=0.2,
    max_tokens=100,
)

print(response.choices[0].message.content)
```

Run it from the repository root:

```bash
python devtools/test_groq.py
```

### Step 4: Set up Google OAuth 2.0 for Gmail and Calendar

Each application user connects their own Google account. Gmail and Calendar access tokens are encrypted before being stored in Supabase; the tools no longer read the shared `credentials/token.json` file. The API obtains the user identity from a verified Supabase Auth bearer token, never from a `user_id` in a request body.

#### 4.1 Create or select a Google Cloud project

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create a project or select the project for this application.
3. Make sure you are using the Google account that you intend to authorize for Gmail and Calendar.

#### 4.2 Enable the APIs

Open **APIs & Services → Library** and enable:

- [Gmail API](https://console.cloud.google.com/apis/library/gmail.googleapis.com)
- [Google Calendar API](https://console.cloud.google.com/apis/library/calendar-json.googleapis.com)

#### 4.3 Configure Google Auth Platform

1. Open **Google Auth Platform** in Google Cloud Console.
2. Configure the app name and user support/contact details required by the console.
3. Configure the audience/user type according to your use case.
4. If the app is in an External **Testing** state, add the Google account you will use as a test user when the console requires it.
5. Open **Data Access** and add the two scopes below.

Required scopes:

```text
https://www.googleapis.com/auth/gmail.send
https://www.googleapis.com/auth/calendar.events.owned
```

What these scopes allow:

- `gmail.send`: send email as the authorized Gmail user.
- `calendar.events.owned`: view and manage events on calendars owned by the authorized user.

Only request scopes that the application needs. Do not add broad Gmail or Calendar scopes unless the code is intentionally changed to use those permissions.

#### 4.4 Create a Web OAuth Client ID

1. Open **Google Auth Platform → Clients** (or the OAuth client credentials page in the current console layout).
2. Create an OAuth client with application type **Web application**.
3. Add the exact value of `GOOGLE_OAUTH_REDIRECT_URI` to the client's authorized redirect URIs, for example `http://localhost:8000/integrations/google/callback`.
4. Configure the matching callback URL in the Google Auth Platform.
5. Add the client ID, secret, and callback URL to the server environment. Do not commit the client secret.

Generate a Fernet key for this deployment and store it as `INTEGRATION_ENCRYPTION_KEY`:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep a secure backup of this key. Existing encrypted credentials cannot be decrypted if the key is lost or changed; key rotation requires a planned re-encryption migration.

#### 4.5 Connect a user's Google account

The user must first sign in through Supabase Auth and call `POST /integrations/google/connect` with the Supabase access token. Open the returned `authorization_url` in the user's browser. Google redirects to the configured callback; the server validates a short-lived, single-use state bound to the initiating user and encrypts the returned credentials before persistence.

The current scopes are deliberately limited to:

- `gmail.send`: send email as the connected Google user.
- `calendar.events.owned`: manage events on calendars owned by that Google user.

`GOOGLE_CALENDAR_EMAIL` and `credentials/token.json` are legacy single-user setup values and are not used by the per-user runtime tools.

### Step 5: Configure environment variables

Create `.env` in the project root. Use the following as a template and adjust any additional variables required by `app/config/settings.py` in your checkout:

```env
# ===========================================
# SUPABASE CONFIGURATION
# ===========================================
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_ANON_KEY=your-supabase-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-supabase-service-role-key

# ===========================================
# AI PROVIDER: GROQ
# ===========================================
AI_PROVIDER=groq
GROQ_API_KEY=gsk_your_groq_api_key
GROQ_CHAT_MODEL=openai/gpt-oss-120b

# ===========================================
# LOCAL EMBEDDING MODEL
# ===========================================
EMBEDDING_MODEL_PATH=models/multilingual-e5-small

# Optional: required only when AI_PROVIDER=openai
# OPENAI_API_KEY=sk-your-openai-api-key

# ===========================================
# GOOGLE OAUTH USER ACCOUNT
# ===========================================
GOOGLE_CALENDAR_ID=primary
GOOGLE_OAUTH_CLIENT_ID=your-web-oauth-client-id
GOOGLE_OAUTH_CLIENT_SECRET=your-web-oauth-client-secret
GOOGLE_OAUTH_REDIRECT_URI=http://localhost:8000/integrations/google/callback
INTEGRATION_ENCRYPTION_KEY=generate-a-unique-fernet-key-for-this-environment

# ===========================================
# APPLICATION SETTINGS
# ===========================================
ENVIRONMENT=development
LOG_LEVEL=INFO
MAX_TOOL_EXECUTIONS_PER_MINUTE=10
```

Notes:

- `AI_PROVIDER=groq` selects Groq for chat completion and agent reasoning.
- `GROQ_API_KEY` is the Groq secret key.
- `GROQ_CHAT_MODEL` must be a model available to your Groq account and compatible with the tool-calling flow.
- Embeddings use the local model in `EMBEDDING_MODEL_PATH`; OpenAI credentials are only needed if `AI_PROVIDER=openai`.
- `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, and `GOOGLE_OAUTH_REDIRECT_URI` configure the server-side Web OAuth flow.
- `INTEGRATION_ENCRYPTION_KEY` encrypts each user's OAuth credentials at rest. Store it as a production secret and back it up securely.
- `GOOGLE_CALENDAR_ID=primary` targets the connected user's primary calendar.

### Step 6: Protect secrets with `.gitignore`

Make sure the following entries are in `.gitignore`:

```gitignore
.env
.env.*
!.env.example
credentials/*.json
```

Do not commit:

- `.env`
- Groq or OpenAI API keys
- `credentials/oauth_client_secret.json`
- `credentials/token.json`
- Supabase service-role keys

If a secret was accidentally pushed to a remote repository, revoke/rotate it at the provider. Removing it in a later commit does not make the exposed secret safe again.

### Step 7: Verify configuration and start the server

From the repository root, with the virtual environment activated:

```bash
# Check Groq settings (if this helper exists in devtools)
python devtools/check_groq_config.py

# Check Python syntax for the edited integration files
python -m py_compile app/config/settings.py
python -m py_compile app/agents/orchestrator.py
python -m py_compile app/services/chat.py
python -m py_compile app/services/google_oauth.py
python -m py_compile app/agents/tools/email_tool.py
python -m py_compile app/agents/tools/calendar_tool.py

# Start FastAPI
uvicorn main:app --reload --port 8000
```

Open the following URLs:

- **Chat UI:** [http://localhost:8000/chat](http://localhost:8000/chat)
- **Tool Marketplace:** [http://localhost:8000/marketplace](http://localhost:8000/marketplace)
- **API docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health check:** [http://localhost:8000/healthz](http://localhost:8000/healthz)

Keep the terminal running while using the application.

---

## 💬 Chat with the Agent

Open [http://localhost:8000/chat](http://localhost:8000/chat) after starting the server.

Example prompts:

```text
Hello! Who are you and what can you do?
```

```text
Explain how Agentic RAG differs from traditional RAG.
```

```text
Send an email to recipient@example.com with subject "Test" and body "Hello from Agentic RAG".
```

```text
Create a calendar event called "Project Meeting" on 2026-12-10 from 10:00 to 10:30 AM.
```

The email and calendar examples perform real actions. Use an address and date/time that you intend to use, and verify the tool result before assuming the action succeeded.

The chat UI uses the agent endpoint and passes conversation history when supported by the frontend. Do not assume browser chat history is persisted to a database unless a separate persistence feature has been implemented.

---

## 📚 API Endpoints

The application exposes the routes registered by `app/main.py`. The main routes documented by the original project include:

| Endpoint | Method | Description |
|---|---|---|
| `/` | GET | Redirect to sign-in and integration marketplace |
| `/healthz` | GET | Health check |
| `/tools` | GET | List registered tools |
| `/tools/catalog` | GET | List supported integrations, including planned providers |
| `/auth/config` | GET | Public Supabase URL and anon key for browser sign-in |
| `/tools/connected` | GET | Authenticated user's connected integrations |
| `/tools/available` | GET | Authenticated user's enabled tool schemas |
| `/tools/{tool_id}/enable` | POST | Enable a connected and authorized tool |
| `/tools/{tool_id}/disable` | POST | Disable a tool |
| `/tools/confirm/{confirmation_id}` | POST | Confirm a short-lived pending action |
| `/tools/executions` | GET | Authenticated user's metadata-only execution history |
| `/integrations/google/connect` | POST | Begin per-user Google OAuth |
| `/integrations/google/callback` | GET | Complete Google OAuth |
| `/integrations/google/disconnect` | POST | Revoke and remove the current user's Google connection |
| `/documents` | GET | List knowledge-base documents |
| `/answer` | POST | RAG question answering |
| `/agent` | POST | Agent reasoning and tool calling |
| `/chat` | GET | Browser chat interface |
| `/marketplace` | GET | Supabase sign-in and integration marketplace |
| `/docs` | GET | FastAPI Swagger documentation |

Check `/docs` for the exact request and response schemas in your current checkout.

### RAG question answering

```bash
curl -X POST "http://localhost:8000/answer" \
  -H "Content-Type: application/json" \
  -d '{"query":"What information is available in the knowledge base?", "top_k": 3}'
```

### Agent request

```bash
curl -X POST "http://localhost:8000/agent" \
  -H "Content-Type: application/json" \
  -d '{"query":"Explain the project and tell me what tools are available.", "top_k": 3}'
```

### Agent request with chat history

```bash
curl -X POST "http://localhost:8000/agent" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Make the meeting 30 minutes long",
    "chat_history": [
      {"role": "user", "content": "Schedule a meeting with alex@example.com tomorrow at 2 PM."},
      {"role": "assistant", "content": "What duration would you prefer?"}
    ],
    "top_k": 3
  }'
```

For tool access, add a valid Supabase access token:

```bash
curl -X GET "http://localhost:8000/tools/available" \
  -H "Authorization: Bearer $SUPABASE_ACCESS_TOKEN"
```

Calling `/agent` without a bearer token remains suitable for RAG-only queries; it will not receive or execute user tools. The server ignores a `user_id` in the request body.

### Apply the tool-platform database schema

The SQL section marked **STEP 8: Extensible, per-user tool platform** in `sql/init_supabase.sql` creates the catalog, per-user integration/settings tables, one-time OAuth/confirmation records, audit history, rate-limit RPCs, and RLS policies. On an existing project, run only that section after the original RAG setup; do not rerun the full initialization script against an existing schema. Existing projects must also apply the marked PKCE migration (`ALTER TABLE` plus the `consume_google_oauth_state_with_verifier` function and grants) before using Google OAuth. The short-lived OAuth state now stores an encrypted PKCE verifier; after deploying this change, start a fresh Google connection.

---

## 🔧 Adding New Tools

The architecture makes it easy to add new agent capabilities:

### 1. Create the Tool (`app/agents/tools/my_tool.py`)

```python
# Directory: yt-agentic-rag/app/agents/tools/my_tool.py

from typing import Dict, Any
from .base import BaseTool

class MyTool(BaseTool):
    """Description of what this tool does."""
    
    @property
    def name(self) -> str:
        return "my_tool_name"
    
    @property
    def description(self) -> str:
        return "A clear description for the LLM"
    
    async def execute(self, param1: str, param2: int = 10, **kwargs) -> Dict[str, Any]:
        """Execute the tool with given parameters."""
        # Your implementation here
        result = do_something(param1, param2)
        return self._success_response({"result": result})

# Export singleton instance
my_tool = MyTool()
```

### 2. Register in Registry (`app/agents/tools/registry.py`)

```python
from .my_tool import my_tool

tool_registry.register(
    my_tool,
    {
        "type": "function",
        "function": {
            "name": "my_tool_name",
            "description": "A concise description for the LLM.",
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"param1": {"type": "string"}},
                "required": ["param1"],
            },
        },
    },
    integration_id="platform",
    requires_confirmation=False,
)
```

Use `integration_id="platform"` for trusted developer tools that need no external connection. Set `requires_confirmation=True` for developer tools that should wait for explicit user approval. Gmail and Calendar execute immediately after the user requests them. Users must still enable the tool in their account. The orchestrator does not need to be edited when adding a registered tool.

Never load user-uploaded Python modules. Use strict schemas and keep credentials out of tool definitions and results.

---
## 🐳 Docker Deployment
```bash
# Build the image
docker build -t fastapi-agentic-rag .

# Run with environment variables
docker run --name fastapi-agentic-rag -p 8080:8080 --env-file .env fastapi-agentic-rag
```

---

## ☁️ Google Cloud Run Deployment

### 1. Deploy the Container

Download the model as described in Step 1, then build and deploy the Docker
image. The selected model files are included in the container; Cloud Run does
not download them from Hugging Face when an instance starts.

### 2. Set Environment Variables

In Cloud Run, add these environment variables:
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `GROQ_API_KEY` (Secret Manager when using Groq)
- `EMBEDDING_MODEL_PATH=/app/models/multilingual-e5-small`
- `GOOGLE_OAUTH_CLIENT_ID`
- `GOOGLE_OAUTH_REDIRECT_URI`
- `GOOGLE_OAUTH_CLIENT_SECRET` (Secret Manager)
- `INTEGRATION_ENCRYPTION_KEY` (Secret Manager; back it up securely)
- `GOOGLE_CALENDAR_ID=primary`

See [DEPLOYMENT.md](DEPLOYMENT.md) for more deployment options.

The Docker build expects the downloaded model at `models/multilingual-e5-small`.
For an existing database, back it up and run
[`sql/migrate_embeddings_to_e5_384.sql`](sql/migrate_embeddings_to_e5_384.sql)
once before re-embedding. It preserves chunk text and IDs but replaces the old
1536-dimensional vectors. After deploying the new code, run
`python -m devtools.reembed_existing_chunks` from the repository root to rebuild
all stored vectors, then create the vector index as described in the migration
file. Fresh database setups use the 384-dimensional schema in
`sql/init_supabase.sql` and do not need the migration.

Apply the tool-platform SQL schema as documented above and configure Supabase Auth. Each user connects their own Google account; do not mount or share a `token.json` file.

---

---

**Built for experimenting with RAG, autonomous agents, and real-world tool integrations.**
