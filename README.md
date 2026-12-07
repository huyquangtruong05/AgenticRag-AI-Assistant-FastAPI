# AgenticRag-AI-Assistant-FastAPI

A FastAPI application that combines retrieval-augmented generation (RAG) with
an AI agent that can use Google integrations. The project is designed for
multiple app users: each user signs in with Supabase Auth and connects their
own Google account.

- **Demo:** [Watch the project demo](https://drive.google.com/file/d/14KEVHEQI9aKa-2YM5wDVf9VmKswgjen_/view?usp=sharing)

## Features

- **RAG question answering:** retrieve relevant text chunks from Supabase
  pgvector and ask a configured chat model to answer with context.
- **Local multilingual embeddings:** `intfloat/multilingual-e5-small` runs on
  the application machine and creates 384-dimensional English/Vietnamese
  vectors.
- **Agent tool calling:** the agent can use tools that are enabled for the
  signed-in user.
- **Per-user identity and integrations:** Supabase Auth supplies the verified
  user identity; Google OAuth connects that user's own Gmail and Calendar.
- **Encrypted Google credentials:** OAuth credentials are encrypted before
  they are stored in Supabase.
- **Web interfaces:** `/chat` for the assistant and `/marketplace` for sign-in,
  Google connection, tool settings, and execution history.
- **API documentation:** interactive FastAPI docs at `/docs`.

### Important data and access model

- The knowledge-base table `rag_chunks` is shared by the application; it is
  not partitioned by app user. Documents seeded by one user are available to
  RAG queries from other users of this deployment.
- Google connections and tool settings are associated with the authenticated
  Supabase user. The server validates the access token and derives the user ID
  from it; a client-supplied `user_id` is not used as authorization.
- Google Drive, GitHub, Slack, Notion, Trello, Jira, Discord, custom HTTP
  tools, and OpenAPI import are listed as future/planned work, not implemented
  integrations.
- Built-in Gmail and Calendar tools are currently registered to execute after
  the user requests the action and the tool is enabled. Google OAuth consent
  grants permissions; it is separate from Supabase email sign-in.

## Architecture

```text
Browser
  ├── /marketplace: Supabase email magic-link sign-in
  └── /chat: authenticated requests to FastAPI
                 ├── Supabase Auth: validates user access tokens
                 ├── Local multilingual E5 model: embeds passages and queries
                 ├── Supabase Postgres + pgvector: shared RAG documents/search
                 ├── Groq (default): chat completion and agent tool calling
                 └── Per-user Google OAuth credentials: Gmail / Calendar APIs
```

The RAG flow chunks and embeds documents, stores vectors in Supabase, embeds a
question, retrieves similar chunks, and sends the retrieved context to the
configured chat model. E5 document embeddings use the `passage:` prefix and
queries use `query:`. The model path is local; chat completion still uses the
configured external AI provider (Groq by default).

## Requirements

- Git
- Python 3.11 recommended
- A Supabase project with the project schema installed
- A Groq API key for the default chat/agent provider
- Internet access to install packages and download the embedding model

## Local setup (Windows)

### 1. Clone the project and create a virtual environment

```cmd
git clone https://github.com/huyquangtruong05/fastapi-agentic-rag.git
cd fastapi-agentic-rag

py -3.11 -m venv venv
venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

In PowerShell, activate the environment with:

```powershell
.\venv\Scripts\Activate.ps1
```

If `py -3.11` is unavailable, install Python 3.11 or use `python` to create
the environment with a compatible Python version.

### 2. Download the local embedding model

Download `intfloat/multilingual-e5-small` into the path expected by the app:

```cmd
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='intfloat/multilingual-e5-small', local_dir='models/multilingual-e5-small')"
```

The model files are large, so the first download can take some time. The
application loads this local directory at inference time and does not
automatically download model weights when the server starts. If the model is
already present in `models\multilingual-e5-small`, skip this step.

`models/` is excluded from Git. Each developer must download the model locally.
To store it elsewhere, set `EMBEDDING_MODEL_PATH` in `.env` to that directory.

### 3. Create and initialize Supabase

1. Create a project at [supabase.com](https://supabase.com/).
2. In the Supabase dashboard, copy the **Project URL**, **anon/public key**,
   and **service_role key**. The project URL must be the base URL, for example
   `https://your-project-id.supabase.co`; do not append `/rest/v1` or
   `/auth/v1`.
3. Open **SQL Editor**, create a query, paste the complete contents of
   [`sql/init_supabase.sql`](sql/init_supabase.sql), and run it on this fresh
   project.
4. Keep the service-role key private. It is for the backend only; do not put it
   in browser code or commit it.

The SQL script creates the pgvector schema and 384-dimensional vector search,
plus the per-user integrations, settings, OAuth state, and tool execution
tables/functions. On startup, the backend checks that the required schema is
available.

**Existing Supabase project:** do not run the full initialization script over
an existing database. Back up the project and apply only the migration steps
that match its current schema. If it still has 1536-dimensional embeddings,
[`sql/migrate_embeddings_to_e5_384.sql`](sql/migrate_embeddings_to_e5_384.sql)
is a one-time migration that replaces the old vectors; after migrating, stored
chunks need to be re-embedded. Existing installations must also apply the
per-user tool platform schema and the marked PKCE verifier migration in
`sql/init_supabase.sql` if those changes have not already been applied.

### 4. Configure `.env`

Copy the example file and edit the copy:

```cmd
copy .env.example .env
notepad .env
```

At minimum, set the Supabase credentials, Groq key, and model path:

```env
SUPABASE_URL=https://your-project-id.supabase.co
SUPABASE_ANON_KEY=your-supabase-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-supabase-service-role-key

AI_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
GROQ_CHAT_MODEL=openai/gpt-oss-120b

EMBEDDING_MODEL_PATH=models/multilingual-e5-small
ENVIRONMENT=development
LOG_LEVEL=INFO
MAX_TOOL_EXECUTIONS_PER_MINUTE=10
```

### 5. Start the server and sign in

With the virtual environment active and the terminal at the repository root:

```cmd
python -m uvicorn main:app --reload --port 8000
```

Wait for `Application startup completed successfully`. Then open:

- [http://localhost:8000/marketplace](http://localhost:8000/marketplace) —
  sign in by email and manage integrations
- [http://localhost:8000/chat](http://localhost:8000/chat) — authenticated chat
- [http://localhost:8000/docs](http://localhost:8000/docs) — interactive API docs
- [http://localhost:8000/healthz](http://localhost:8000/healthz) — backend and
  Supabase health check

Sign in at `/marketplace` first; the chat page requires an active sign-in
session and redirects to the marketplace when the session is missing or
expired.

## API overview

Use `/docs` for exact schemas and responses.

| Method | Path                               | Purpose                                                 |
| ------ | ---------------------------------- | ------------------------------------------------------- |
| `GET`  | `/healthz`                         | Application/database health check                       |
| `GET`  | `/chat`                            | Browser chat interface                                  |
| `GET`  | `/marketplace`                     | Email sign-in and integration settings                  |
| `GET`  | `/auth/config`                     | Public Supabase URL and anon key for browser auth       |
| `GET`  | `/documents`                       | Built-in sample documents                               |
| `POST` | `/seed`                            | Chunk, embed, and save documents                        |
| `POST` | `/answer`                          | RAG question answering without tool calls               |
| `POST` | `/agent`                           | RAG plus user-authorized agent tools                    |
| `GET`  | `/tools`                           | Built-in tool definitions                               |
| `GET`  | `/tools/catalog`                   | Implemented and planned integration catalog             |
| `GET`  | `/tools/connected`                 | Current user's connected integrations                   |
| `GET`  | `/tools/available`                 | Current user's enabled and authorized tools             |
| `POST` | `/integrations/google/connect`     | Start Google OAuth for the signed-in user               |
| `GET`  | `/integrations/google/callback`    | Complete Google OAuth                                   |
| `POST` | `/integrations/google/disconnect`  | Disconnect the signed-in user's Google account          |
| `POST` | `/tools/{tool_id}/enable`          | Enable a tool for the signed-in user                    |
| `POST` | `/tools/{tool_id}/disable`         | Disable a tool for the signed-in user                   |
| `GET`  | `/tools/executions`                | Current user's tool execution history                   |
| `POST` | `/tools/confirm/{confirmation_id}` | Confirm a pending action if required by its tool policy |

`/answer` performs retrieval and generates a response only. `/agent` can also
request tools; without a valid Supabase access token it has no user tools.

## Project layout

```text
app/
  agents/              Agent orchestration and tool execution
  config/              Settings and Supabase client/database operations
  data/                Built-in sample knowledge-base documents
  schemas/             API and tool request/response schemas
  services/            RAG, embeddings, chat, auth, and Google OAuth
static/
  chat.html            Authenticated chat interface
  marketplace.html     Supabase sign-in and per-user tool settings
sql/
  init_supabase.sql    Fresh database schema and tool platform
  migrate_embeddings_to_e5_384.sql
devtools/              Setup checks and database maintenance scripts
tests/                 Automated tests
main.py                Uvicorn entry point
requirements.txt       Python dependencies
.env.example           Local environment template
```
