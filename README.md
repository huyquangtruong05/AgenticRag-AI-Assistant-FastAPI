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

**Traditional RAG**

```text
Query → Retrieve → Generate Answer
```

**Agentic RAG**

```text
Query → Retrieve → Reason → Decide → Call Tool (if needed) → Answer
```

Depending on the request, the agent can retrieve information, answer a question, send an email, or create a calendar event.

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
                                      │     Google OAuth 2.0   │
                                      └────────────┬───────────┘
                                                   │
                                      ┌────────────▼───────────┐
                                      │ Gmail API / Calendar API│
                                      └────────────────────────┘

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
git clone https://github.com/ShenSeanChen/launch-agentic-rag.git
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

Keep the `service_role` key private. Do not expose it in frontend code or commit it to Git.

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

## 🧪 Testing Gmail and Calendar tools

### Test Gmail

Send a request to `/agent` asking the agent to send an email. For example:

```json
{
  "query": "Send a test email to recipient@example.com with subject 'Agentic RAG Test' and body 'The Gmail OAuth integration is working.'",
  "top_k": 3
}
```

Verify all of the following:

1. The response indicates the `send_email` tool was called.
2. `tool_results` contains a successful result and Gmail message ID.
3. The message appears in the authorized Gmail account's **Sent** folder.

### Test Google Calendar

Send a request such as:

```json
{
  "query": "Create a calendar event named 'Agentic RAG Test' on 2026-12-10 from 10:00 to 10:30 AM in Asia/Ho_Chi_Minh timezone.",
  "top_k": 3
}
```

Verify:

1. The response indicates the `create_calendar_event` tool was called.
2. `tool_results` contains a successful result and event ID.
3. The event appears in [Google Calendar](https://calendar.google.com/).
4. If Google returns conference details, check the returned Meet link.

A successful HTTP status alone does not prove that an action succeeded. Inspect the JSON response, `tool_calls`, `tool_results`, and the destination service.

---

## 🔧 Troubleshooting

### `ModuleNotFoundError: No module named 'app'`

Run commands from the repository root, not from inside `devtools`:

```bash
cd D:\fastapi-agentic-rag
venv\Scripts\activate.bat
python devtools/check_groq_config.py
```

For standalone scripts under `devtools`, add the project root to `sys.path` before importing `app` modules:

```python
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
```

### `IndentationError`

Make sure Python files have no unexpected leading indentation at module level. Run:

```bash
python -m py_compile app/agents/tools/calendar_tool.py
python -m py_compile app/agents/tools/email_tool.py
```

### Groq `401` / authentication error

- Check that `GROQ_API_KEY` is present in `.env`.
- Make sure the key has not been revoked or copied with extra quotes/spaces.
- Restart Uvicorn after changing `.env`.
- Never paste the full API key into logs, screenshots, or public issues.

### Groq `429` / rate limit

The Groq free tier has model- and account-specific rate limits. Check the Groq Console usage/limits page, wait for the relevant limit window to reset, or select another currently available model that supports tool calling.

### OpenAI embedding quota error

The current embedding service still uses OpenAI. A Groq chat key does not replace `OPENAI_API_KEY` for embeddings. Check the OpenAI API billing/quota for the key used by the embedding service, or complete a separate embedding-provider migration before removing the OpenAI configuration.

### Google OAuth token not found

Check that:

```text
credentials/oauth_client_secret.json
```

exists and run:

```bash
python devtools/google_oauth_setup.py
```

### Google OAuth `invalid_grant` or revoked token

The saved refresh token may have been revoked, expired, or invalidated. Remove only `credentials/token.json` (keep the OAuth client JSON), then authorize again:

```bash
python devtools/google_oauth_setup.py
```

### Gmail or Calendar `403` / insufficient permissions

- Confirm the Gmail API and Google Calendar API are enabled in the selected Google Cloud project.
- Confirm the OAuth app requested these scopes:

```text
https://www.googleapis.com/auth/gmail.send
https://www.googleapis.com/auth/calendar.events.owned
```

- If scopes changed after `token.json` was created, remove the old token and run OAuth setup again so the user can grant the updated permissions.
- Confirm `GOOGLE_CALENDAR_EMAIL` matches the account that completed OAuth authorization.

### The API returns HTTP 200 but the response contains an error

Inspect the response body. HTTP 200 from the FastAPI route does not necessarily mean the LLM completed successfully or that a Gmail/Calendar action was executed. Check `text`, `tool_calls`, `tool_results`, and the server logs.

---

## 🔐 Security Notes

- Keep `.env`, API keys, OAuth client secrets, and `token.json` private.
- Do not commit user OAuth tokens to Git.
- Request only the Google OAuth scopes needed by the tools.
- The authorized Google account can send email and create/manage events within the granted scopes. Protect the local machine and token file accordingly.
- For a multi-user or public deployment, do not reuse one developer's Desktop OAuth token for all users. Implement an appropriate web OAuth flow, secure per-user token storage, and deployment-specific secret management first.

---

## ☁️ Deployment Notes

The OAuth flow documented here uses a **Desktop OAuth client** and a local browser callback. It is intended for local development and a single authorized Google account.

Do not use the old Service Account / Domain-Wide Delegation deployment instructions with this OAuth implementation. A hosted production deployment needs a separately designed OAuth web flow (redirect URI, callback endpoint, secure token persistence, and per-user authorization as appropriate). The existing Desktop OAuth setup should not be assumed to work unchanged on Cloud Run or another headless server.

---

## 📁 Original Project and Further Development

This project is based on the Agentic RAG architecture that extends a conventional RAG pipeline with autonomous tool calling. The current local changes add Groq as the LLM provider and replace Google Service Account/DWD authentication with Google OAuth 2.0 for a personal Google account.

Potential future improvement:

- Migrate embeddings from OpenAI to a free-tier or local embedding model.
- Re-embed all stored documents after changing the embedding model. Vectors from different embedding models must not be mixed, even if they have the same dimensions.
- Add secure token persistence and a dedicated web OAuth flow before deploying for multiple users.

---

## 🤝 Contributing

1. Create a feature branch.
2. Implement the change in the appropriate module.
3. Add or update tests and tool schemas where needed.
4. Run `py_compile` and relevant integration tests.
5. Submit a pull request with setup and behavior changes documented.

---

## 📄 License and Attribution

Refer to the upstream repository's `LICENSE` file for the applicable license. Retain required copyright and attribution notices when redistributing or modifying the original project.

---

**Built for experimenting with RAG, autonomous agents, and real-world tool integrations.**
