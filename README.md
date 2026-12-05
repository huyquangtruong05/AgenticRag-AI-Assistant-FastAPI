# Agentic RAG

A FastAPI application for retrieval-augmented question answering and agent tool
calling. It uses Supabase with pgvector for document storage and vector search,
Groq for chat completions and tool calling, and a local multilingual embedding
model for English and Vietnamese text.

This guide covers running the project locally. The primary setup uses Python;
an optional local Docker setup is included at the end.

## What the application uses

| Component | Service |
|---|---|
| API and web interface | FastAPI |
| Chat and agent reasoning | Groq |
| Text embeddings | Local `intfloat/multilingual-e5-small` model, 384 dimensions |
| Vector database | Supabase Postgres with pgvector |
| Optional email and calendar tools | Gmail API and Google Calendar API with per-user Google OAuth |

The embedding model runs on the local machine and does not send document or
query text to an embedding API. Chat and agent requests do call Groq and are
subject to the model availability and usage limits of your Groq account.

## Prerequisites

- Git
- Python 3.11 recommended
- A Supabase project
- A Groq API key
- Internet access to download Python packages and the embedding model

Google Cloud credentials are only needed if you want to enable Gmail or Google
Calendar tools. They are not needed for the basic RAG chat.

## Run locally on Windows

Open Command Prompt or PowerShell and run commands from the project directory.
The examples below use Command Prompt.

### 1. Get the code and install dependencies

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

If `py -3.11` is unavailable, install Python 3.11 or use the `python` command
for an installed compatible version.

### 2. Download the local embedding model

Run this from the repository root. The model files are large, so the first
download may take a while.

```cmd
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='intfloat/multilingual-e5-small', local_dir='models/multilingual-e5-small')"
```

The application loads the model from `models/multilingual-e5-small` and does
not download it when the server starts. If you have already downloaded this
model into that directory, skip this step.

### 3. Create and configure a Supabase project

1. Create a project at [supabase.com](https://supabase.com/).
2. In the Supabase dashboard, find the project URL, anon/public key, and
   service-role key. These are used for `SUPABASE_URL`, `SUPABASE_ANON_KEY`,
   and `SUPABASE_SERVICE_ROLE_KEY`.
3. Open **SQL Editor**, create a query, paste the **entire**
   [`sql/init_supabase.sql`](sql/init_supabase.sql) file, and run it.
   This initializes the RAG tables, vector search functions, and the
   per-user integration tables required by the application.

Do not expose or commit the service-role key. Do not rerun the full
initialization script on a database that already contains project data. For an
existing database, follow the applicable migration comments in the SQL files;
in particular, the embedding column, `match_chunks` function, and model must
all use the same 384 dimensions.

### 4. Configure environment variables

Copy the example file and edit the copy:

```cmd
copy .env.example .env
notepad .env
```

Set at least these values:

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
```

Use the model name currently available to your Groq account if the example
model is no longer available. Leave the Google OAuth values in `.env` blank if
you are not setting up Gmail or Calendar. The `.env` file is ignored by Git;
never commit it or share its secret values.

### 5. Start the server

Make sure the virtual environment is active and the terminal is at the
repository root (the directory containing `main.py`):

```cmd
uvicorn main:app --reload --port 8000
```

Keep this terminal open while using the app. On startup, the application
connects to Supabase and checks that the required tables and functions exist.

Open:

- Chat: [http://localhost:8000/chat](http://localhost:8000/chat)
- Tool marketplace and sign-in: [http://localhost:8000/marketplace](http://localhost:8000/marketplace)
- API documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
- Health check: [http://localhost:8000/healthz](http://localhost:8000/healthz)

The health check should report an `ok` status and a connected database.

### 6. Add documents and try RAG

An empty `rag_chunks` table has no knowledge for the RAG system to retrieve.
In `/chat`, use **Save to Database** to save the displayed documents. You can
also open `/docs` and call `POST /seed`; without a document list, that endpoint
seeds the built-in sample documents. The endpoint creates local embeddings and
stores the text and vectors in Supabase.

After seeding, ask a question in `/chat` or try `POST /answer` in `/docs`.
Seeding does not require rerunning the database SQL or the re-embedding script.
The re-embedding script is only for rebuilding vectors for chunks already
stored in an existing database after changing embedding models.

If the vector index was created while `rag_chunks` was empty, rebuild it after
the first seed in Supabase SQL Editor:

```sql
DROP INDEX IF EXISTS public.rag_chunks_vec_idx;

CREATE INDEX rag_chunks_vec_idx
    ON public.rag_chunks USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
```

This only rebuilds the search index; it does not delete or re-embed chunks.

## Optional: Gmail and Google Calendar

The basic RAG chat does not require Google OAuth. To enable the per-user
Gmail and Calendar tools:

1. In a Google Cloud project, enable the **Gmail API** and **Google Calendar
   API**.
2. Configure Google Auth Platform and create a **Web application** OAuth
   client. Add this exact authorized redirect URI:
   `http://localhost:8000/integrations/google/callback`
3. In Supabase Auth URL Configuration, allow this redirect URL:
   `http://localhost:8000/marketplace`
4. Put the OAuth client ID and secret into `GOOGLE_OAUTH_CLIENT_ID` and
   `GOOGLE_OAUTH_CLIENT_SECRET` in `.env`, and set:
   `GOOGLE_OAUTH_REDIRECT_URI=http://localhost:8000/integrations/google/callback`
5. Generate a Fernet key and set it as `INTEGRATION_ENCRYPTION_KEY`:

   ```cmd
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

   Add these scopes to the Google OAuth consent configuration:
   `https://www.googleapis.com/auth/gmail.send` and
   `https://www.googleapis.com/auth/calendar.events.owned`.

Keep a secure backup of the encryption key. Existing encrypted Google
credentials cannot be decrypted if the key is lost or changed. Each user signs
in through Supabase Auth at `/marketplace` and connects their own Google
account. Only grant the OAuth scopes the app requires.

Email sending and calendar event creation have real effects. Test with
accounts and recipients you control.

## Useful endpoints

| Method and path | Purpose |
|---|---|
| `GET /healthz` | Check application and database connectivity |
| `GET /chat` | Open the browser chat |
| `GET /marketplace` | Open sign-in and integration settings |
| `POST /seed` | Embed and save supplied or built-in sample documents |
| `POST /answer` | Retrieve relevant chunks and answer a question |
| `POST /agent` | Run the agent; user-scoped tools require a valid Supabase access token |
| `GET /docs` | Explore request and response schemas |

Use `/docs` for the exact request formats supported by this checkout.

## Run locally with Docker (optional)

Download the embedding model and create `.env` as described above, then run
these commands from the repository root:

```cmd
docker build -t fastapi-agentic-rag .
docker run --rm --name fastapi-agentic-rag -p 8000:8080 --env-file .env fastapi-agentic-rag
```

Open [http://localhost:8000/chat](http://localhost:8000/chat). The `--rm`
option removes the container after it stops; data is stored in Supabase, not
in the container.

## Troubleshooting

- **`ModuleNotFoundError: No module named 'app'`**: Run commands from the
  repository root. For project scripts under `devtools`, use module form, for
  example `python -m devtools.reembed_existing_chunks`.
- **Embedding model directory not found**: Confirm the model was downloaded to
  `models/multilingual-e5-small` and that `EMBEDDING_MODEL_PATH` in `.env`
  matches.
- **Startup says the Supabase schema or permissions are incomplete**: Confirm
  the project URL and service-role key, then verify the required SQL schema was
  applied. On a new Supabase project, run the full initialization script once.
- **RAG has no useful answer**: Seed documents first and check that
  `rag_chunks` contains rows with non-null 384-dimensional embeddings.
- **Groq authentication, model, or rate-limit error**: Recheck `GROQ_API_KEY`,
  confirm the configured model is available to your account, and check your
  account's current limits.

## Development tests

After configuring `.env`, run from the repository root with dependencies installed:

```cmd
python -m unittest discover -s tests
```

The tests do not replace checking the Supabase schema, model files, and API
credentials needed to run the application.
