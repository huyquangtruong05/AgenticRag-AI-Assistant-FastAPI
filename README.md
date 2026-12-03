# 🤖 Agentic RAG AI Backend

A FastAPI application that combines **Retrieval-Augmented Generation (RAG)** with an autonomous agent, tool calling, Gmail, and Google Calendar integrations.

This version documents the changes made to the original project during local setup:

- **Groq** is used for chat completion, agent reasoning, and tool calling.
- **OpenAI Embeddings** are still used by the current embedding service. The LLM has been moved to Groq, but the embedding migration is not complete.
- **Google OAuth 2.0** is used to access a personal Google account. Service Account authentication and Domain-Wide Delegation are no longer used by the Gmail and Calendar tools.
- A browser-based chat interface is available at `/chat`.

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
| Multi-turn Chat | Pass chat history to the agent for context-aware follow-up questions |
| Web Chat UI | Chat with the agent at `/chat` |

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
                         │   Reasoning + Tool Loop  │
                         └───────┬───────────┬──────┘
                                 │           │
                    ┌────────────▼───┐   ┌───▼────────────────┐
                    │    Groq LLM    │   │    Tool Registry   │
                    │ Chat + Tools   │   └───┬────────────┬───┘
                    └────────────────┘       │            │
                                      ┌──────▼─────┐ ┌────▼─────────┐
                                      │  Gmail Tool│ │ Calendar Tool│
                                      └──────┬─────┘ └────┬─────────┘
                                             │            │
                                      ┌──────▼────────────▼─────┐
                                      │     Google OAuth 2.0    │
                                      └────────────┬────────────┘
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
| Email | Gmail API + Google OAuth 2.0 | Uses the Google account that authorized the app |
| Calendar | Google Calendar API + Google OAuth 2.0 | Uses the authorized account's primary calendar by default |

**Embedding migration is not included in this version.** Changing the LLM provider to Groq does not automatically move document/query embedding generation away from OpenAI. If OpenAI API quota is unavailable, RAG retrieval or document ingestion may fail even though the Groq chat endpoint itself works.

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
│   │       ├── registry.py          # Tool registration and execution
│   │       ├── email_tool.py        # Gmail tool (Google OAuth 2.0)
│   │       └── calendar_tool.py     # Calendar tool (Google OAuth 2.0)
│   │
│   ├── services/
│   │   ├── rag.py                   # RAG pipeline
│   │   ├── embedding.py             # Current OpenAI embedding service
│   │   ├── chat.py                  # Chat completion service (Groq/OpenAI-compatible)
│   │   ├── chunker.py               # Text chunking utilities
│   │   └── google_oauth.py          # Shared Google OAuth credentials/API clients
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
├── credentials/
│   ├── oauth_client_secret.json     # Downloaded Google OAuth Desktop Client JSON
│   └── token.json                   # Generated OAuth access/refresh token
│
├── sql/
│   └── init_supabase.sql            # Supabase schema and pgvector setup
│
├── static/
│   └── chat.html                    # Browser chat interface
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
- An OpenAI API key for the current embedding implementation.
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
```

Run project commands from the repository root (the directory containing `main.py`). This is important for imports such as `app.config.settings` and `app.services.google_oauth`.

### Step 2: Set up Supabase

1. Create a project at [Supabase](https://supabase.com/).
2. Open **Project Settings → API** and copy the Project URL and keys used by this project.
3. Open **SQL Editor** in the Supabase dashboard.
4. Run the SQL in `sql/init_supabase.sql`.
5. Confirm that the vector table and match function referenced by `app/config/database.py` are present.

Keep the `service_role` key private. Do not expose it in frontend code or commit it to Git.### Step 2: Set Up Supabase (Vector Database)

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

The current Gmail and Calendar tools use **Google OAuth 2.0 user credentials**. They do not use a Service Account or Domain-Wide Delegation.

This lets the application act on behalf of the Google account that explicitly grants permission. Use the same personal Google account for OAuth authorization and `GOOGLE_CALENDAR_EMAIL`.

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

#### 4.4 Create an OAuth Client ID

1. Open **Google Auth Platform → Clients** (or the OAuth client credentials page in the current console layout).
2. Create an OAuth client with application type **Desktop app**.
3. Give it a recognizable name, for example `Agentic RAG Desktop Client`.
4. Download the client JSON file.
5. Create the `credentials` directory at the project root if it does not exist.
6. Rename the downloaded file to `oauth_client_secret.json` and place it here:

```text
credentials/oauth_client_secret.json
```

The setup script uses this local Desktop OAuth client to open a browser and receive the authorization callback.

#### 4.5 Authorize the Google account and create `token.json`

The project includes `devtools/google_oauth_setup.py` for first-time authorization.

Run from the repository root:

```bash
python devtools/google_oauth_setup.py
```

The script should:

1. Open a browser window.
2. Let you sign in to the intended Google account.
3. Ask you to grant the Gmail and Calendar scopes.
4. Receive the OAuth callback locally.
5. Save the credentials to `credentials/token.json`.

After successful authorization, the folder should contain:

```text
credentials/
├── oauth_client_secret.json
└── token.json
```

`token.json` contains sensitive OAuth credentials, including token information that may allow the application to refresh access. **Never commit or share this file.** If the token is revoked, deleted, or invalid, run the setup script again and authorize the account.

#### 4.6 How the tools use OAuth

Both tools use the shared helper in `app/services/google_oauth.py`:

```python
# Gmail API
build_google_service("gmail", "v1")

# Google Calendar API
build_google_service("calendar", "v3")
```

The helper loads the saved user credentials and refreshes the access token when possible. Gmail sends messages as the authorized user (`userId="me"`). Calendar creates events on the configured calendar, normally `primary`.

The Calendar tool uses `Asia/Ho_Chi_Minh` as its default timezone in the modified version. The event creator is the authorized Google account; the tool can add other email addresses as attendees and request Google Meet conference details.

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
# EMBEDDING PROVIDER (CURRENTLY OPENAI)
# ===========================================
OPENAI_API_KEY=sk-your-openai-api-key
OPENAI_EMBED_MODEL=text-embedding-3-small

# ===========================================
# GOOGLE OAUTH USER ACCOUNT
# ===========================================
GOOGLE_CALENDAR_EMAIL=your_personal_gmail@gmail.com
GOOGLE_CALENDAR_ID=primary

# ===========================================
# APPLICATION SETTINGS
# ===========================================
ENVIRONMENT=development
LOG_LEVEL=INFO
```

Notes:

- `AI_PROVIDER=groq` selects Groq for chat completion and agent reasoning.
- `GROQ_API_KEY` is the Groq secret key.
- `GROQ_CHAT_MODEL` must be a model available to your Groq account and compatible with the tool-calling flow.
- `OPENAI_API_KEY` remains necessary while `app/services/embedding.py` uses OpenAI embeddings.
- `GOOGLE_CALENDAR_EMAIL` must be the same Google account authorized by `google_oauth_setup.py`.
- `GOOGLE_CALENDAR_ID=primary` targets the authorized account's primary calendar.
- The OAuth client JSON and `token.json` are file-based credentials under `credentials/`; they are not placed in `.env` by this implementation.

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
| `/healthz` | GET | Health check |
| `/tools` | GET | List registered tools |
| `/documents` | GET | List knowledge-base documents |
| `/answer` | POST | RAG question answering |
| `/agent` | POST | Agent reasoning and tool calling |
| `/chat` | GET | Browser chat interface |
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

class ToolRegistry:
    def _register_default_tools(self):
        self.register(calendar_tool)
        self.register(email_tool)
        self.register(my_tool)  # Add your tool here
```

### 3. Add Tool Schema (`app/schemas/tool_schemas.py`)

```python
TOOL_DEFINITIONS.append({
    "type": "function",
    "function": {
        "name": "my_tool_name",
        "description": "A clear description for the LLM to understand when to use this tool",
        "parameters": {
            "type": "object",
            "properties": {
                "param1": {
                    "type": "string",
                    "description": "What this parameter is for"
                },
                "param2": {
                    "type": "integer",
                    "description": "Optional parameter with default"
                }
            },
            "required": ["param1"]
        }
    }
})
```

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

Deploy your Agentic RAG application to **Google Cloud Run** to make your FastAPI backend and chatbot accessible over the Internet.

The deployment architecture uses:

- **Groq API** – LLM inference, agent reasoning, and tool calling.
- **Google OAuth 2.0** – Authentication with your personal Google account.
- **Gmail API** – Send emails from your personal Gmail account.
- **Google Calendar API** – Create events on your personal Google Calendar.
- **Supabase** – Store document embeddings and perform vector similarity searches.

> **Important:** The current local OAuth implementation uses `InstalledAppFlow.run_local_server()`. This flow is intended for local development. Before deploying to Cloud Run, implement the Google OAuth 2.0 Web Server Flow, including an HTTPS callback endpoint and secure persistent storage for OAuth tokens.

### 1. Deployment Prerequisites

Before deploying, make sure you have:

- A working FastAPI application running locally.
- A valid Groq API key.
- A configured Supabase project.
- Gmail API and Google Calendar API enabled.
- A Google OAuth 2.0 Web Application Client ID.
- Google Cloud CLI (`gcloud`) installed.
- Docker installed (optional if using Cloud Build).

Useful resources:

- [Google Cloud Console](https://console.cloud.google.com/)
- [Google Cloud Run](https://console.cloud.google.com/run)
- [Groq Console](https://console.groq.com/)
- [Google OAuth Documentation](https://developers.google.com/identity/protocols/oauth2/web-server)

### 2. Prepare Google OAuth 2.0 for Cloud Run

The local Desktop OAuth flow cannot be used directly as the production authentication flow for Cloud Run.

Create a separate OAuth Client for the deployed application.

#### 2.1 Create a Web Application OAuth Client

1. Open [Google Auth Platform](https://console.cloud.google.com/auth/clients).
2. Select your Google Cloud project.
3. Click **Create Client**.
4. Choose **Web application**.
5. Enter an application name, such as `Agentic RAG Cloud Run`.
6. Configure the authorized redirect URI:

```text
https://YOUR_CLOUD_RUN_URL/oauth2/callback
```

Replace `YOUR_CLOUD_RUN_URL` with your actual Cloud Run service hostname.

The OAuth callback endpoint must be implemented in FastAPI before this flow can work.

#### 2.2 Implement the Web Server OAuth Flow

The production application must provide:

- `/auth/google` – Redirect the user to Google's authorization page.
- `/oauth2/callback` – Handle Google's authorization response and exchange the authorization code for tokens.

Request offline access so the application can refresh access tokens without requiring the user to sign in every time.

Use the following scopes:

```text
https://www.googleapis.com/auth/gmail.send
https://www.googleapis.com/auth/calendar.events.owned
```

The authorized Google account will be the personal Gmail account used by the application to send emails and create calendar events.

#### 2.3 Store OAuth Credentials Securely

The OAuth credentials contain sensitive information:

- OAuth Client ID and Client Secret.
- Access Token.
- Refresh Token.

Never commit these credentials to GitHub.

Use [Google Cloud Secret Manager](https://console.cloud.google.com/security/secret-manager) or another secure persistent storage solution.

The application must be able to retrieve and refresh its Google OAuth credentials after Cloud Run instances restart or scale to zero.

Do not rely on the container's local filesystem as permanent token storage.

### 3. Configure Google Cloud APIs and Services

Enable the required Google Cloud services:

```bash
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com
```

Create a dedicated runtime service account for Cloud Run:

```bash
gcloud iam service-accounts create agentic-rag-runtime \
  --display-name="Agentic RAG Cloud Run Runtime"
```

This service account is used to access Google Cloud resources such as Secret Manager.

**It is not a Google Workspace Service Account for Gmail impersonation.**

No Domain-Wide Delegation is required.

Grant the runtime service account permission to access the required secrets. Prefer granting access to individual secrets rather than the entire project.

Required role:

```text
roles/secretmanager.secretAccessor
```

Google Cloud Run documentation:

[Configure secrets for Cloud Run services](https://cloud.google.com/run/docs/configuring/services/secrets)

### 4. Configure Environment Variables and Secrets

Configure the following variables in Cloud Run.

#### 4.1 Application Configuration

```env
ENVIRONMENT=production
LOG_LEVEL=INFO

# AI Provider
AI_PROVIDER=groq
GROQ_CHAT_MODEL=openai/gpt-oss-120b

# Supabase
SUPABASE_URL=your-supabase-project-url
SUPABASE_ANON_KEY=your-supabase-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-supabase-service-role-key

# OpenAI Embedding (temporary)
OPENAI_EMBED_MODEL=text-embedding-3-small

# Google Account
GOOGLE_CALENDAR_EMAIL=your-personal@gmail.com
GOOGLE_CALENDAR_ID=primary
```

> **Note:** The current embedding implementation still uses OpenAI. Keep `OPENAI_API_KEY` configured until the embedding service has been migrated to another provider.

#### 4.2 Store API Keys and OAuth Credentials

Store the following sensitive values in Secret Manager:

| Secret | Description |
|---|---|
| `groq-api-key` | Groq API key |
| `openai-api-key` | OpenAI embedding API key (temporary) |
| `google-oauth-client` | Google OAuth Web Application Client credentials |
| `google-oauth-tokens` | Authorized Google OAuth token credentials |

Example commands:

```bash
# Create Groq API key secret
gcloud secrets create groq-api-key \
  --replication-policy="automatic"

# Add Groq API key version
printf '%s' "$GROQ_API_KEY" | \
  gcloud secrets versions add groq-api-key \
  --data-file=-

# Create Google OAuth client secret
gcloud secrets create google-oauth-client \
  --replication-policy="automatic"

# Upload OAuth client credentials
gcloud secrets versions add google-oauth-client \
  --data-file=credentials/oauth_client_secret.json

# Create Google OAuth token secret
gcloud secrets create google-oauth-tokens \
  --replication-policy="automatic"

# Upload authorized OAuth credentials
gcloud secrets versions add google-oauth-tokens \
  --data-file=credentials/token.json
```

If a secret already exists, add a new version instead of creating it again.

> **Important:** The OAuth token must be generated using the Web Application OAuth Client intended for the Cloud Run deployment. The example assumes the authorization process has already been completed and the token has been securely obtained.

The current local `google_oauth.py` implementation reads and writes `credentials/token.json`. Before using Secret Manager, update the authentication module to load credentials from secure production storage and handle token refresh without attempting to overwrite a read-only mounted secret.

### 5. Build and Push the Docker Image

Select your Google Cloud project:

```bash
gcloud config set project YOUR_PROJECT_ID
```

Set your deployment region:

```bash
gcloud config set run/region asia-southeast1
```

Create an Artifact Registry repository:

```bash
gcloud artifacts repositories create agentic-rag \
  --repository-format=docker \
  --location=asia-southeast1 \
  --description="Agentic RAG Docker Images"
```

Build and push the application image using Cloud Build:

```bash
gcloud builds submit \
  --tag asia-southeast1-docker.pkg.dev/YOUR_PROJECT_ID/agentic-rag/app:latest \
  .
```

Replace `YOUR_PROJECT_ID` with your actual Google Cloud project ID.

### 6. Deploy to Cloud Run

Deploy the Docker image:

```bash
gcloud run deploy fastapi-agentic-rag \
  --image asia-southeast1-docker.pkg.dev/YOUR_PROJECT_ID/agentic-rag/app:latest \
  --region asia-southeast1 \
  --platform managed \
  --service-account=agentic-rag-runtime@YOUR_PROJECT_ID.iam.gserviceaccount.com \
  --memory=1Gi \
  --cpu=1 \
  --min=0 \
  --max=2
```

Configure environment variables and Secret Manager references in the Cloud Run service configuration.

Make sure the container listens on:

```text
0.0.0.0:$PORT
```

Cloud Run uses the `PORT` environment variable, which defaults to `8080`.

**Security recommendation:** Do not expose the application publicly without application-level authentication and authorization. The Agent has permission to send emails and create calendar events using your personal Google account. Unauthorized users must not be allowed to invoke these tools.

For a private deployment, configure Cloud Run authentication. For a public demonstration, implement application-level login, access controls, and confirmation for sensitive actions before allowing tool execution.

### 7. Access Your Deployed Application

After a successful deployment, Cloud Run provides an HTTPS service URL.

Example:

```text
https://fastapi-agentic-rag-xxxxx.asia-southeast1.run.app
```

Available endpoints:

| Endpoint | Description |
|---|---|
| `/` | Application root |
| `/chat` | Agentic RAG Chat UI |
| `/docs` | FastAPI Swagger documentation |
| `/healthz` | Application health check |
| `/agent` | Agent reasoning and tool calling |
| `/answer` | Traditional RAG question answering |

Open the `/chat` endpoint to interact with your deployed Agentic RAG application.

### 8. Deployment Architecture

```text
                    Internet
                       |
                       v
              Google Cloud Run
                       |
                       v
                 FastAPI Backend
                       |
          +------------+------------+
          |            |            |
          v            v            v
      Groq API      Supabase    Google OAuth 2.0
      LLM/Tools    Vector DB          |
                                     |
                          +----------+----------+
                          |                     |
                          v                     v
                      Gmail API            Calendar API
                          |                     |
                          v                     v
                  Personal Gmail       Personal Google Calendar
```

### 9. Deployment Cost and Free Tier

Google Cloud Run provides a free usage allowance, subject to the current pricing conditions and regional availability.

For low-traffic personal projects, the free allowance may be sufficient.

Recommended cost-saving settings:

- Request-based billing.
- Minimum instances: `0`.
- Set a maximum instance count.
- Monitor usage through Google Cloud Billing.
- Configure budget alerts.

Check the official pricing page:

[Google Cloud Run Pricing](https://cloud.google.com/run/pricing)

Other services, including Groq, Supabase, Secret Manager, and embedding providers, have their own pricing and usage limits.

### 10. Important Security Considerations

- Never commit `.env`, OAuth Client Secrets, or OAuth Token files.
- Keep Groq and other API keys in Secret Manager.
- Store Google Refresh Tokens in secure persistent storage.
- Use HTTPS for OAuth redirect URIs in production.
- Do not share one personal Google OAuth token with untrusted users.
- Protect `/agent` from unauthorized requests.
- Require appropriate confirmation before executing sensitive actions such as sending emails or creating calendar events.
- Restrict Cloud Run maximum instances and monitor API usage.
- Use the least-privilege permissions for the Cloud Run runtime identity.

For more deployment details, refer to:

- [Google Cloud Run Documentation](https://cloud.google.com/run/docs)
- [Google OAuth 2.0 Web Server Flow](https://developers.google.com/identity/protocols/oauth2/web-server)
- [Google Cloud Secret Manager](https://cloud.google.com/secret-manager/docs)
- [Groq API Documentation](https://console.groq.com/docs)

---

**Note:** The deployment configuration above describes the target production architecture. The current local OAuth implementation must be adapted to the Web Server Flow and persistent token storage before deploying the Gmail and Calendar integration to Cloud Run.
---

---

**Built for experimenting with RAG, autonomous agents, and real-world tool integrations.**
