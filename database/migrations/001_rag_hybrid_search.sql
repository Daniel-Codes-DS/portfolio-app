-- ============================================================
-- Migration 001: Hybrid RAG (pgvector + Full-Text Search + RRF)
-- Run in Supabase Dashboard -> SQL Editor
-- ============================================================

-- 1. Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- 2. Financial documents metadata table
CREATE TABLE IF NOT EXISTS financial_documents (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    portfolio_id  uuid REFERENCES portfolios(id) ON DELETE CASCADE,
    ticker        text,
    title         text NOT NULL,
    doc_type      text NOT NULL DEFAULT 'research', -- '10k' | 'etf_factsheet' | 'broker_statement' | 'research'
    storage_path  text,
    metadata      jsonb NOT NULL DEFAULT '{}'::jsonb,
    status        text NOT NULL DEFAULT 'ready',    -- 'processing' | 'ready' | 'failed'
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_financial_documents_user_portfolio
    ON financial_documents(user_id, portfolio_id, created_at DESC);

ALTER TABLE financial_documents ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'financial_documents'
          AND policyname = 'financial_documents_owner_all'
    ) THEN
        CREATE POLICY "financial_documents_owner_all"
            ON financial_documents FOR ALL
            USING (auth.uid() = user_id)
            WITH CHECK (auth.uid() = user_id);
    END IF;
END $$;

-- 3. Document chunks table with vector(768) + generated tsvector ('simple' config for Hebrew+English)
CREATE TABLE IF NOT EXISTS document_chunks (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id   uuid REFERENCES financial_documents(id) ON DELETE CASCADE NOT NULL,
    user_id       uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    portfolio_id  uuid REFERENCES portfolios(id) ON DELETE CASCADE,
    ticker        text,
    chunk_index   int NOT NULL,
    content       text NOT NULL,
    metadata      jsonb NOT NULL DEFAULT '{}'::jsonb, -- page_num, section, source_name, doc_type
    embedding     vector(768),
    fts           tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chunks_portfolio_id ON document_chunks(portfolio_id);
CREATE INDEX IF NOT EXISTS idx_chunks_user_id ON document_chunks(user_id);
CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON document_chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_ticker ON document_chunks(ticker);
CREATE INDEX IF NOT EXISTS idx_chunks_fts ON document_chunks USING GIN (fts);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON document_chunks
    USING hnsw (embedding vector_cosine_ops);

ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'document_chunks'
          AND policyname = 'document_chunks_owner_all'
    ) THEN
        CREATE POLICY "document_chunks_owner_all"
            ON document_chunks FOR ALL
            USING (auth.uid() = user_id)
            WITH CHECK (auth.uid() = user_id);
    END IF;
END $$;

-- 4. Hybrid search RPC combining Vector Cosine Similarity + Full-Text Search via RRF
CREATE OR REPLACE FUNCTION hybrid_search_chunks(
    query_text text,
    query_embedding vector(768),
    match_user_id uuid,
    match_portfolio_id uuid DEFAULT NULL,
    match_count int DEFAULT 20,
    rrf_k int DEFAULT 60,
    search_mode text DEFAULT 'hybrid'
)
RETURNS TABLE (
    id uuid,
    document_id uuid,
    ticker text,
    content text,
    metadata jsonb,
    vector_score float,
    fts_score float,
    rrf_score float
)
LANGUAGE sql STABLE
AS $$
WITH semantic AS (
    SELECT c.id,
           1 - (c.embedding <=> query_embedding) AS v_score,
           ROW_NUMBER() OVER (ORDER BY c.embedding <=> query_embedding) AS rank_ix
    FROM document_chunks c
    WHERE c.user_id = match_user_id
      AND (match_portfolio_id IS NULL OR c.portfolio_id = match_portfolio_id OR c.portfolio_id IS NULL)
      AND c.embedding IS NOT NULL
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count * 2
),
lexical AS (
    SELECT c.id,
           ts_rank_cd(c.fts, websearch_to_tsquery('simple', query_text)) AS f_score,
           ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.fts, websearch_to_tsquery('simple', query_text)) DESC) AS rank_ix
    FROM document_chunks c
    WHERE c.user_id = match_user_id
      AND (match_portfolio_id IS NULL OR c.portfolio_id = match_portfolio_id OR c.portfolio_id IS NULL)
      AND c.fts @@ websearch_to_tsquery('simple', query_text)
    LIMIT match_count * 2
),
combined AS (
    SELECT COALESCE(s.id, l.id) AS id,
           COALESCE(s.v_score, 0.0) AS vector_score,
           COALESCE(l.f_score, 0.0) AS fts_score,
           CASE search_mode
               WHEN 'dense'   THEN COALESCE(1.0 / (rrf_k + s.rank_ix), 0.0)
               WHEN 'lexical' THEN COALESCE(1.0 / (rrf_k + l.rank_ix), 0.0)
               ELSE COALESCE(1.0 / (rrf_k + s.rank_ix), 0.0) + COALESCE(1.0 / (rrf_k + l.rank_ix), 0.0)
           END AS rrf_score
    FROM semantic s
    FULL OUTER JOIN lexical l ON s.id = l.id
)
SELECT dc.id, dc.document_id, dc.ticker, dc.content, dc.metadata,
       comb.vector_score::float, comb.fts_score::float, comb.rrf_score::float
FROM combined comb
JOIN document_chunks dc ON dc.id = comb.id
WHERE comb.rrf_score > 0
ORDER BY comb.rrf_score DESC
LIMIT match_count;
$$;
