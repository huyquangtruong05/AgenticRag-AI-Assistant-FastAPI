# Cloud Run Deployment Guide

## 🚨 Quick Fix for Current Deployment Failure

The deployment failed because Cloud Run needs environment variables. Here's how to fix it:

### 1. Set Environment Variables in Cloud Run

Go to your Cloud Run service and set these environment variables:

```bash
# Required Supabase Configuration
SUPABASE_URL=your_supabase_url_here
SUPABASE_ANON_KEY=your_supabase_anon_key_here  
SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key_here

# Groq chat configuration
AI_PROVIDER=groq
GROQ_API_KEY=store_as_a_secret
GROQ_CHAT_MODEL=openai/gpt-oss-120b

# Local embedding model, included in the Docker image
EMBEDDING_MODEL_PATH=/app/models/multilingual-e5-small

# Application Configuration
ENVIRONMENT=production
LOG_LEVEL=INFO

# Per-user Google OAuth and credential encryption
GOOGLE_OAUTH_CLIENT_ID=your_web_oauth_client_id
GOOGLE_OAUTH_CLIENT_SECRET=store_as_a_secret
GOOGLE_OAUTH_REDIRECT_URI=https://your-service-url/integrations/google/callback
GOOGLE_CALENDAR_ID=primary
INTEGRATION_ENCRYPTION_KEY=store_as_a_secret
MAX_TOOL_EXECUTIONS_PER_MINUTE=10
```

### 2. Deploy with Environment Variables via CLI

```bash
gcloud run deploy yt-rag \
  --source . \
  --platform managed \
  --region us-east1 \
  --allow-unauthenticated \
  --set-env-vars="SUPABASE_URL=your_url,SUPABASE_ANON_KEY=your_key,AI_PROVIDER=groq,GROQ_CHAT_MODEL=openai/gpt-oss-120b,EMBEDDING_MODEL_PATH=/app/models/multilingual-e5-small,ENVIRONMENT=production,LOG_LEVEL=INFO,GOOGLE_OAUTH_CLIENT_ID=your_client_id,GOOGLE_OAUTH_REDIRECT_URI=https://your-service-url/integrations/google/callback,GOOGLE_CALENDAR_ID=primary" \
  --set-secrets="SUPABASE_SERVICE_ROLE_KEY=supabase-service-role:latest,GROQ_API_KEY=groq-api-key:latest,GOOGLE_OAUTH_CLIENT_SECRET=google-oauth-client-secret:latest,INTEGRATION_ENCRYPTION_KEY=integration-encryption-key:latest" \
  --timeout=300 \
  --memory=2Gi \
  --cpu=2 \
  --max-instances=10 \
  --port=8080
```

Before building the image, download `intfloat/multilingual-e5-small` into
`models/multilingual-e5-small` as described in the README. The Dockerfile copies
only the model configuration, tokenizer files, and `model.safetensors` into the
image; the duplicate PyTorch, ONNX, and OpenVINO weights are excluded. The
`.gcloudignore` file includes only those required model files in source uploads
while `.gitignore` keeps the downloaded model out of Git.

The local model uses 384-dimensional vectors. For an existing Supabase database,
back it up, run `sql/migrate_embeddings_to_e5_384.sql` once, deploy the new
application, then run `python -m devtools.reembed_existing_chunks` from the
repository root to regenerate vectors for all stored chunks. The SQL migration
preserves chunk text and IDs but replaces old vectors. Create the IVFFlat index
after re-embedding, as instructed at the end of the migration file. Do not run
this migration against a fresh database initialized from the updated
`sql/init_supabase.sql`.

### 3. Alternative: Use Cloud Console

1. Go to [Cloud Run Console](https://console.cloud.google.com/run)
2. Click on your `yt-rag` service
3. Click "Edit & Deploy New Revision"
4. Go to "Variables & Secrets" tab
5. Add the environment variables listed above
6. Click "Deploy"

## 🔧 What Was Fixed

1. **Dockerfile improvements:**
   - Added non-root user for security
   - Use `${PORT:-8080}` to respect Cloud Run's PORT variable
   - Added `--timeout-keep-alive 0` for better Cloud Run compatibility

2. **Environment variable handling:**
   - App now requires proper environment variables to start
   - Clear error messages if variables are missing

## 🚀 Testing the Deployment

Once deployed, test these endpoints:

```bash
# Health check
curl https://your-service-url/healthz

# Chat interface
curl https://your-service-url/chat

# Seed documents
curl -X POST https://your-service-url/seed

# Ask question
curl -X POST https://your-service-url/answer \
  -H "Content-Type: application/json" \
  -d '{"query": "Can I return shoes?"}'
```

## 📝 Notes

- **Memory**: Set to at least 1GB for AI operations
- **Timeout**: Set to 300s for embedding operations
- **CPU**: 1 CPU should be sufficient for moderate load
- **Concurrency**: Default (80) should work well

## 🔐 Security

- Store the Supabase service-role key, Google OAuth client secret, and Fernet encryption key in Secret Manager. Never expose them to the browser or LLM.
- The `/auth/config` endpoint exposes only the Supabase project URL and public anon key for browser sign-in. Keep the Supabase anon key constrained by correct Row Level Security policies.
- Configure Supabase Auth email delivery (custom SMTP is recommended) and allow `http://localhost:8000/marketplace` in the Auth redirect URL settings for local testing.
- Users enter their own email and verify a passwordless sign-in link; Supabase Auth creates the app's internal user identity on first verification. Google OAuth is a separate consent step for Gmail and Calendar.
- Require valid user access tokens for `/tools/*` user-management routes and per-user tool execution.
- Run the **STEP 8: Extensible, per-user tool platform** section of `sql/init_supabase.sql` once in the existing Supabase SQL Editor. It creates the marketplace tables and grants the backend service role access required by the app. Do not rerun the full initial RAG schema script on a populated database. Existing installations must also apply the marked PKCE migration block in STEP 8 (the `oauth_states` column, new state-consumption function, and grants) before connecting Google accounts.
- Configure the exact Google Web OAuth callback URL in Google Cloud; each user connects their own account through `/integrations/google/connect`.
- Users can sign in at `/marketplace`, connect Google, and enable tools. The `/chat` page asks for explicit approval before email sending or calendar-event creation.
- Custom HTTP tools, SSRF protections for those tools, OpenAPI import, and non-Google provider OAuth are not implemented in this phase.
