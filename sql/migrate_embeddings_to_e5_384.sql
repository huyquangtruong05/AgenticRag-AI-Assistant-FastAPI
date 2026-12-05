-- One-time migration for an existing database using OpenAI 1536-dimensional
-- embeddings. Back up the database before running this script.
--
-- This preserves chunk text, source, and IDs, but replaces old vectors.
-- Deploy the local E5 embedding code and re-seed documents after this succeeds.

BEGIN;

DROP FUNCTION IF EXISTS public.match_chunks(vector, integer, double precision);
DROP INDEX IF EXISTS public.rag_chunks_vec_idx;

ALTER TABLE public.rag_chunks DROP COLUMN embedding;
ALTER TABLE public.rag_chunks ADD COLUMN embedding vector(384);

CREATE OR REPLACE FUNCTION public.match_chunks (
  query_embedding vector(384),
  match_count int DEFAULT 6,
  min_similarity float DEFAULT 0.0
)
RETURNS TABLE (
  chunk_id text,
  source text,
  text text,
  similarity float,
  created_at timestamptz
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  SELECT
    rag_chunks.chunk_id,
    rag_chunks.source,
    rag_chunks.text,
    1 - (rag_chunks.embedding <=> query_embedding) as similarity,
    rag_chunks.created_at
  FROM rag_chunks
  WHERE 1 - (rag_chunks.embedding <=> query_embedding) >= min_similarity
  ORDER BY rag_chunks.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;

GRANT EXECUTE ON FUNCTION public.match_chunks(vector, integer, double precision)
    TO service_role;

COMMIT;

-- After re-seeding documents, create the vector index:
-- CREATE INDEX rag_chunks_vec_idx
--     ON public.rag_chunks USING ivfflat (embedding vector_cosine_ops)
--     WITH (lists = 100);
