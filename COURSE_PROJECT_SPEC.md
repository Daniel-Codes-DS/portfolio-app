# מסמך אפיון וארכיטקטורה — פרויקט גמר: מערכת AI ארגונית לניתוח תיקי השקעות (`portfolio-app`)

> [!IMPORTANT]
> מסמך זה מהווה את תוכנית האב (Blueprint) להפיכת אפליקציית `portfolio-app` הקיימת למערכת AI ארגונית מלאה מקצה לקצה, המכסה את **כל 4 חלקי הסילבוס** בקורס *למידה עמוקה ובינה מלאכותית יוצרת* (שבועות 1–13), תוך התאמה לסביבת **CPU מקומי + Google Colab GPU** ומגבלות הייצור ב-**Render (512 MB RAM) / Vercel / Supabase Free Tier**.

---

## 1. תקציר מנהלים ומטרת פרויקט הגמר

### הבעיה העסקית (Business Problem)
משקיעים פרטיים ויועצים נדרשים כיום לשלב מידע ממספר מקורות לא-אחידים: קבצי ברוקר (CSV/Excel/PDF/צילומי מסך), נתוני שוק היסטוריים, חדשות פיננסיות, דוחות כספיים (10-K / דפי עובדות של ETF) והנחיות רגולטוריות. מערכות קיימות מסתפקות במדדים תיאוריים בדיעבד או בצ'אטבוט גנרי החשוף להזיות (Hallucinations) ולמתן עצות השקעה אסורות רגולטורית.

**מטרת פרויקט הגמר:** בניית מערכת AI ארגונית-אנליטית מקצה לקצה לניהול, חיזוי סיכונים, תחקור מסמכים מבוסס-ראיות וניתוח תיקי השקעות פרטיים, תוך הקפדה על:
1. **מודלי למידה עמוקה ייעודיים (PyTorch + Transformers):** חיזוי תנודתיות ומשטר סיכון, זיהוי חריגות לא מפוקח, ניתוח סנטימנט מחדשות ושילוב מולטי-מודאלי.
2. **אחזור מידע מדויק (Hybrid RAG + Reranking):** מענה מבוסס מסמכים פיננסיים אמיתיים עם ציטוט מקורות ובקרת הזיות.
3. **אורקסטרציית סוכנים ותקינה (Tool-Using Agents + FastMCP):** הפעלת כלים בזמן אמת וחשיפת יכולות המערכת בסטנדרט MCP.
4. **בקרה ארגונית ורגולציה (Guardrails & Auditability):** אכיפת שפה תיאורית-אנליטית בלבד (ללא פקודות "קנה/מכור"), אימות מספרי מול נתוני אמת, ומעקב עלויות/השהיות ב-`ai_audit_logs`.

### נקודת הפתיחה הקיימת במאגר (`Baseline`)
המערכת הקיימת כבר כוללת תשתית יציבה בפריסת ענן חיה:
* **Backend (FastAPI):** [main.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/main.py) כולל ניהול תיקים ([portfolios.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/routers/portfolios.py)), חישוב מדדים מ-`yfinance` ([metrics.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/metrics.py)), חילוץ מולטי-מודאלי ראשוני מ-PDF/תמונה דרך Gemini ([data_loader.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/data_loader.py)), צנרת 5 סוכני CrewAI עם פרומפטים סטטיים ([ai_analysis.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/ai_analysis.py)), הפקת PDF ([pdf_report.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/pdf_report.py)), Rate Limiting ([rate_limit.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/rate_limit.py)) ואינטגרציית Sentry.
* **Frontend (React + Vite + Recharts):** ממשק Wyn Enterprise ב-[PortfolioDetail.jsx](file:///c:/העברית/מדע המידע/portfolio-app/frontend/src/pages/PortfolioDetail.jsx), תמיכה מלאה ב-RTL (עברית/אנגלית), סימולטור איזון מחדש ([RebalancingSimulator.jsx](file:///c:/העברית/מדע המידע/portfolio-app/frontend/src/components/RebalancingSimulator.jsx)) וגרפי תשואה ופיזור.
* **תשתית ונתונים:** Supabase (Auth + PostgreSQL עם RLS + Storage ב-[schema.sql](file:///c:/העברית/מדע המידע/portfolio-app/database/schema.sql)), Render (Backend) ו-Vercel (Frontend).

---

## 2. מטריצת כיסוי מול הסילבוס (Syllabus Traceability Matrix)

הטבלה הבאה ממפה **כל שבוע בסילבוס (שבועות 1–13)** לפיצ'ר עסקי אמיתי בתוך `portfolio-app`, כולל סביבת ההרצה והמודול המממש:

| חלק ושבוע | נושא בסילבוס | סטטוס נוכחי | מימוש קונקרטי ב-`portfolio-app` | סביבת הרצה | מיקום קוד / מחברת |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **חלק א' · שבוע 1** | מבוא ל-PyTorch: טנזורים, GPU, Autograd, Backprop, לולאת אימון ותיקוף | חסר | תשתית אימון נקייה ב-PyTorch (Train/Val/Test split כרונולוגי לסדרות עתיות, AdamW, LR Scheduler, Early Stopping, ניטור Loss) | Colab GPU / CPU | `notebooks/01_pytorch_lstm_autoencoder_multimodal.ipynb` |
| **חלק א' · שבוע 2** | ארכיטקטורות בסיס: MLP, CNN, Dropout, BatchNorm לטקסט ולסדרות | חסר | השוואת מודל ייחוס MLP מול 1D-CNN על חלונות תשואה יומיים (OHLCV + אינדיקטורים) לחיזוי תנודתיות | Colab GPU | `notebooks/01_pytorch_lstm_autoencoder_multimodal.ipynb` |
| **חלק א' · שבוע 3** | LSTM לרצפים, Embedding לקטגוריות, Autoencoder לא מפוקח | חסר | **1) LSTM** לחיזוי תנודתיות וסיכון ל-30 יום קדימה; **2) Embedding** לסקטור/סוג נכס; **3) Autoencoder** לזיהוי חריגות התנהגות ומצב שוק קיצוני לפי שגיאת שחזור | Colab (אימון) + CPU/ONNX (הסקה) | `backend/app/engine/ml/lstm_vol.py`, `autoencoder_anomaly.py` |
| **חלק א' · שבוע 4** | מודלים מאומנים לראייה ממוחשבת (YOLO, SAM 3, DINOv3) וכוונון | חסר | זיהוי וחיתוך אזורי טבלאות בדוחות ברוקר/צילומי מסך (Layout/Table Region Detection) כהכנה ל-OCR + השוואה כמותית במחברת | Colab GPU | `notebooks/02_visual_document_understanding_ocr.ipynb` |
| **חלק א' · שבוע 5** | טרנספורמרים, `transformers`, BERT, Bi-Encoder ו-Cross-Encoder | חסר | **1) FinBERT (`ProsusAI/finbert`)** לציון סנטימנט על חדשות מניות התיק; **2) Bi-Encoder + Cross-Encoder** (`ms-marco-MiniLM-L-6-v2`) לחיפוש סמנטי ו-Reranking | Local CPU / HF Inference API | `backend/app/engine/ml/sentiment.py`, `rag/reranker.py` |
| **חלק א' · שבוע 6** | רשתות מרובות מודאליות + הבנת מסמכים חזותית (LayoutLM/Donut/DeepSeek-OCR) | קיים חלקית | **1) `MultimodalRiskNet`:** היתוך PyTorch של וקטור LSTM + הטמעת FinBERT + פיצ'רים טבלאיים (MLP+Sector Embedding) לציון סיכון אחוד ב-`StrengthGauge`; **2) השוואת VDU (Donut/DeepSeek-OCR/Gemini)** לחילוץ דוחות ברוקר | Colab GPU (אימון/בנצ'מרק) + CPU/ONNX | `backend/app/engine/ml/multimodal_risk.py`, `notebooks/02_visual_document_understanding_ocr.ipynb` |
| **חלק ב' · שבוע 7** | LLM, ספקים/עלות/השהיה, הכנת מסמכים לא מובנים + בקרה אנושית (HITL) | קיים חלקית | שדרוג [data_loader.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/data_loader.py): המרת PDF ל-Markdown מובנה, ניקוי טקסט, חילוץ טבלאות עם ציון ביטחון, **מסך אישור/עריכה אנושית (HITL)** לפני שמירה, ומדידת עלות/השהיה לכל ספק | Local CPU + Render + React | `backend/app/routers/portfolios.py`, `DocumentUploadHITLModal.jsx` |
| **חלק ב' · שבוע 8** | כוונון עדין: מלא לעומת PEFT / LoRA והשוואת מודלי הטמעה | חסר | מחברת QLoRA/LoRA (`peft` + `trl`) לכוונון מודל פתוח קטן (`Qwen2.5-3B-Instruct`) לסגנון דוחות אנליסט בעברית ללא המלצות אסורות + השוואת **Base מול LoRA** ומדידת Embeddings | Colab T4 GPU | `notebooks/03_lora_peft_financial_hebrew.ipynb` |
| **חלק ג' · שבוע 9** | קליטת מסמכים, Chunking, מאגרי וקטורים, מטא-נתונים וחיפוש היברידי | חסר | צנרת קליטת דוחות (10-K, דפי ETF, מחקרים), Chunking עם מטא-נתונים (`ticker`, `doc_type`, `page`), **Supabase `pgvector` + Postgres FTS (BM25)** עם מיזוג **RRF** | Local CPU + Supabase | `backend/app/engine/rag/ingestion.py`, `chunking.py`, `hybrid_search.py` |
| **חלק ג' · שבוע 10** | RAG בסיסי ומתקדם (Multi-Query, Reranking, Compression), הערכה ובקרת הזיות | חסר | **Multi-Query Expansion + Cross-Encoder Reranking + Contextual Compression** + ציטוטי מקור מחייבים + ממשק **"שאל את התיק"** + חבילת הערכה (`Recall@5`, `MRR`, `Faithfulness`) | Local CPU + Gemini + Eval Suite | `backend/app/engine/rag/pipeline.py`, `eval/run_rag_eval.py`, `PortfolioRagChat.jsx` |
| **חלק ד' · שבוע 11** | סוכני AI, Function Calling, זיכרון, מערכות מרובות סוכנים ודפוסי כשל | קיים חלקית | שדרוג 5 סוכני CrewAI ב-[ai_analysis.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/ai_analysis.py) מסוכני פרומפט-סטטי ל-**Tool-Using Agents** עם כלים אמיתיים (RAG, LSTM, FinBERT, סימולציית איזון) וזיכרון תיק | Local CPU + Render | `backend/app/engine/ai_analysis.py`, `agent_tools.py` |
| **חלק ד' · שבוע 12** | פרוטוקול MCP (`FastMCP`), Tools/Resources/Prompts, Guardrails וביקורת (Audit) | חסר | **שרת `FastMCP`** עצמאי ותקני + מנוע **Guardrails** דטרמיניסטי וסטטיסטי לבדיקת ציות רגולטורי ועקביות מספרית + טבלת `ai_audit_logs` | Local CPU + Supabase | `backend/mcp_server.py`, `backend/app/engine/guardrails.py` |
| **חלק ד' · שבוע 13** | מערכת AI שלמה מקצה לקצה: UI/API, הערכה, פריסה וניטור | קיים חלקית | איחוד הצנרת המלאה ב-[analysis.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/routers/analysis.py), מסך **"AI System & Eval Monitor"** להצגת מדדים ולוגי ביקורת ב-React, ואימות פריסה | Render + Vercel + Supabase | `frontend/src/components/AiMonitorTab.jsx`, `backend/app/routers/audit.py` |

---

## 3. ארכיטקטורת מערכת כוללת (System Architecture)

### דיאגרמת רכיבים ושכבות

```mermaid
flowchart TD
    UI["Frontend: React + Vite + Recharts (RTL Dashboard, HITL Modal, RAG Chat, AI Monitor)"]
    API["FastAPI Backend + Auth & Rate Limit (Render / Local)"]
    AGENTS["CrewAI Multi-Agent Orchestrator (Tool-Using Agents + Memory)"]
    MCP["FastMCP Server (Tools, Resources, Prompts)"]
    GUARD["Enterprise Guardrails & Numeric Fact-Checker"]
    ML["ML & NLP Engine (LSTM Vol, Autoencoder Anomaly, Multimodal Net, FinBERT, Reranker)"]
    RAG["Hybrid RAG Pipeline (Chunking, Embeddings, pgvector + FTS RRF, Compression)"]
    DB["Supabase (Auth, Postgres + pgvector, Storage, ai_audit_logs)"]
    EXT["External Market & LLM APIs (Yahoo Finance, Gemini / HF Inference API)"]
    COLAB["Offline Training & Eval (Google Colab GPU: PyTorch, VDU/OCR, QLoRA, RAG Eval)"]

    UI -->|"REST + JWT"| API
    API --> AGENTS
    API --> RAG
    API --> ML
    MCP -->|"Calls shared engines"| RAG
    MCP -->|"Calls shared engines"| ML
    AGENTS -->|"Tool calls"| RAG
    AGENTS -->|"Tool calls"| ML
    AGENTS --> GUARD
    GUARD -->|"Writes trace & metrics"| DB
    RAG -->|"Hybrid RRF query"| DB
    ML -->|"Stores predictions"| DB
    API -->|"Fetches prices & news"| EXT
    AGENTS -->|"LLM inference"| EXT
    COLAB -.->|"Exports compact weights (.pt/.onnx) & eval_results.json"| ML
```

### זרימת בקשת ניתוח מרובת-סוכנים משולבת RAG, ML ו-Guardrails

```mermaid
sequenceDiagram
    participant U as "User (React UI)"
    participant B as "FastAPI (/analysis)"
    participant ML as "PyTorch + FinBERT Engine"
    participant RAG as "Hybrid RAG (pgvector + Reranker)"
    participant C as "CrewAI Tool-Using Agents"
    participant G as "Guardrails & Audit Logger"
    participant DB as "Supabase (Postgres + Storage)"

    U->>B: "POST /portfolios/{id}/analysis?lang=he"
    B->>ML: "Run LSTM Vol + Autoencoder Anomaly + FinBERT News Sentiment"
    ML-->>B: "Risk scores, anomaly flags, sentiment index"
    B->>C: "Launch Crew with Portfolio Metrics + Tools"
    C->>RAG: "Tool Call: search_financial_docs(tickers, risk_topics)"
    RAG-->>C: "Top-K Reranked Chunks with Citations"
    C-->>B: "Draft Hebrew Report + Target Weights JSON"
    B->>G: "Validate Compliance (no buy/sell) & Numeric Grounding"
    alt "Guardrail Violation Detected"
        G-->>C: "Request Rewrite with Violation Details"
        C-->>G: "Corrected Report"
    end
    G->>DB: "Insert ai_audit_logs (tokens, latency, cost, groundedness)"
    B->>DB: "Save analysis_runs + Upload PDF to Storage"
    B-->>U: "Return Analysis + ML Risk + Guardrail Badge"
```

### אסטרטגיית תשתית דו-מצבית: `Local CPU + Colab GPU` מול `Render Free Tier (512 MB RAM)`
מכיוון שהשרת ב-Render מוגבל ל-**512 MB RAM** ואילו הפיתוח המקומי רץ על CPU עם אימון כבד ב-Google Colab GPU, הארכיטקטורה מפרידה בצורה נקייה בין **אימון (Offline)** ל**הסקה (Inference)**:

1. **סביבת אימון ובנצ'מרק (Google Colab GPU):**
   * אימון רשתות PyTorch (`LSTM`, `1D-CNN`, `MLP`, `Autoencoder`, `MultimodalRiskNet`), כוונון QLoRA/LoRA, ובנצ'מרק OCR/VDU רצים במחברות בתיקיית `notebooks/`.
   * תוצרי האימון נשמרים כמשקולות קומפקטיות (`*.pt` / `*.onnx` בגודל טיפוסי של פחות מ-`10 MB`) יחד עם קובצי `eval_results.json` לתוך המאגר (`backend/app/engine/ml/weights/` ו-`eval/`).
2. **מצב הסקה נשלט במשתנה סביבה (`INFERENCE_MODE`):**
   * **`INFERENCE_MODE=local` (פיתוח והדגמה מקומית על CPU):** מפעיל מקומית את PyTorch (`torch` CPU), טעינת `ProsusAI/finbert` ו-`cross-encoder/ms-marco-MiniLM-L-6-v2` ו-Embeddings מקומיים/API.
   * **`INFERENCE_MODE=cloud` (ייצור ב-Render 512 MB RAM):** אינו טוען `torch` / `transformers` כבדים לזיכרון השרת! במקום זאת:
     * מודלי ה-PyTorch שלנו (LSTM, Autoencoder, Multimodal MLP) מיוצאים ל-**ONNX Runtime (`onnxruntime`)** או משקולות NumPy קלות (~15–30 MB RAM בלבד).
     * חישוב Embeddings, סנטימנט ו-Reranking מתבצעים דרך **Gemini Embedding API / Hugging Face Inference API** (עם Fallback חינני אם המפתח חסר), כך שצריכת הזיכרון ב-Render נשארת מתחת ל-~280 MB ונמנעת קריסת OOM.

---

## 4. שינויים בסכמת מסד הנתונים (Database Schema Extensions — Supabase SQL)

הטבלאות החדשות שומרות על הקונבנציות הקיימות ב-[schema.sql](file:///c:/העברית/מדע המידע/portfolio-app/database/schema.sql): מפתחות `uuid`, חותמות זמן `timestamptz`, ומדיניות **Row Level Security (RLS)** קפדנית לפי `auth.uid()`.

### 4.1 הפעלת הרחבת וקטורים (`pgvector`)
```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### 4.2 טבלת מסמכים פיננסיים (`financial_documents`)
```sql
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

ALTER TABLE financial_documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY "financial_documents_owner_all"
    ON financial_documents FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
```

### 4.3 טבלת מקטעים ואינדקס היברידי (`document_chunks` + RRF RPC)
```sql
CREATE TABLE IF NOT EXISTS document_chunks (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id   uuid REFERENCES financial_documents(id) ON DELETE CASCADE NOT NULL,
    user_id       uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    portfolio_id  uuid REFERENCES portfolios(id) ON DELETE CASCADE,
    ticker        text,
    chunk_index   int NOT NULL,
    content       text NOT NULL,
    metadata      jsonb NOT NULL DEFAULT '{}'::jsonb, -- page_num, section, source_name
    embedding     vector(768),
    fts           tsvector GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chunks_portfolio_id ON document_chunks(portfolio_id);
CREATE INDEX IF NOT EXISTS idx_chunks_ticker ON document_chunks(ticker);
CREATE INDEX IF NOT EXISTS idx_chunks_fts ON document_chunks USING GIN (fts);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON document_chunks
    USING hnsw (embedding vector_cosine_ops);

ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;

CREATE POLICY "document_chunks_owner_all"
    ON document_chunks FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- פונקציית חיפוש היברידי המשלבת Vector Similarity + Full-Text Search עם RRF
CREATE OR REPLACE FUNCTION hybrid_search_chunks(
    query_text text,
    query_embedding vector(768),
    match_user_id uuid,
    match_portfolio_id uuid DEFAULT NULL,
    match_count int DEFAULT 20,
    rrf_k int DEFAULT 60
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
           COALESCE(1.0 / (rrf_k + s.rank_ix), 0.0) + COALESCE(1.0 / (rrf_k + l.rank_ix), 0.0) AS rrf_score
    FROM semantic s
    FULL OUTER JOIN lexical l ON s.id = l.id
)
SELECT dc.id, dc.document_id, dc.ticker, dc.content, dc.metadata,
       comb.vector_score::float, comb.fts_score::float, comb.rrf_score::float
FROM combined comb
JOIN document_chunks dc ON dc.id = comb.id
ORDER BY comb.rrf_score DESC
LIMIT match_count;
$$;
```

### 4.4 טבלת תחזיות למידה עמוקה וסנטימנט (`ml_predictions`)
```sql
CREATE TABLE IF NOT EXISTS ml_predictions (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    portfolio_id           uuid REFERENCES portfolios(id) ON DELETE CASCADE NOT NULL,
    ticker                 text NOT NULL,
    model_name             text NOT NULL, -- 'lstm_vol_v1' | 'autoencoder_v1' | 'multimodal_v1'
    predicted_vol_30d      numeric,
    anomaly_score          numeric,
    sentiment_score        numeric,       -- [-1.0, 1.0]
    sentiment_label        text,          -- 'positive' | 'neutral' | 'negative'
    multimodal_risk_score  numeric,       -- [0, 100]
    model_version          text NOT NULL DEFAULT 'v1.0',
    created_at             timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ml_predictions_portfolio ON ml_predictions(portfolio_id, created_at DESC);
ALTER TABLE ml_predictions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "ml_predictions_owner_all"
    ON ml_predictions FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
```

### 4.5 טבלת ביקורת, עלויות ומעקות בטיחות (`ai_audit_logs`)
```sql
CREATE TABLE IF NOT EXISTS ai_audit_logs (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id               uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    portfolio_id          uuid REFERENCES portfolios(id) ON DELETE CASCADE,
    run_type              text NOT NULL,  -- 'crew_analysis' | 'rag_chat' | 'doc_extraction' | 'mcp_tool'
    model_provider        text NOT NULL,  -- 'google_gemini' | 'huggingface' | 'local_pytorch'
    model_name            text NOT NULL,
    prompt_tokens         int DEFAULT 0,
    completion_tokens     int DEFAULT 0,
    latency_ms            int DEFAULT 0,
    estimated_cost_usd    numeric(10, 6) DEFAULT 0,
    guardrail_passed      boolean NOT NULL DEFAULT true,
    guardrail_violations  jsonb NOT NULL DEFAULT '[]'::jsonb,
    groundedness_score    numeric(4, 3),
    created_at            timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ai_audit_user_created ON ai_audit_logs(user_id, created_at DESC);
ALTER TABLE ai_audit_logs ENABLE ROW LEVEL SECURITY;

CREATE POLICY "ai_audit_logs_owner_select"
    ON ai_audit_logs FOR SELECT
    USING (auth.uid() = user_id);

CREATE POLICY "ai_audit_logs_owner_insert"
    ON ai_audit_logs FOR INSERT
    WITH CHECK (auth.uid() = user_id);
```

---

## 5. מבנה תיקיות מוצע (Target Directory Structure)

הקבצים החדשים משתלבים בצורה נקייה במאגר הקיים ללא שבירת קוד קיים:

```text
portfolio-app/
├── COURSE_PROJECT_SPEC.md
├── backend/
│   ├── mcp_server.py                        # שרת FastMCP (Tools, Resources, Prompts)
│   └── app/
│       ├── engine/
│       │   ├── ai_analysis.py               # שדרוג CrewAI לכלים + זיכרון
│       │   ├── agent_tools.py               # כלי CrewAI (RAG, PyTorch, FinBERT, Rebalance)
│       │   ├── guardrails.py                # אכיפת רגולציה, בדיקת מספרים וניסוח מחדש
│       │   ├── data_loader.py               # שדרוג PDF→Markdown, ציוני ביטחון ו-HITL
│       │   ├── ml/
│       │   │   ├── lstm_vol.py              # טעינת והסקת LSTM לחיזוי תנודתיות
│       │   │   ├── autoencoder_anomaly.py   # זיהוי חריגות לא מפוקח (Reconstruction Error)
│       │   │   ├── multimodal_risk.py       # היתוך Time-Series + FinBERT + Tabular
│       │   │   ├── sentiment.py             # ניתוח סנטימנט חדשות ב-FinBERT
│       │   │   └── weights/                 # משקולות מאומנות (.onnx / .pt < 10MB)
│       │   └── rag/
│       │       ├── ingestion.py             # קליטת PDF/Markdown וניהול מסמכים
│       │       ├── chunking.py              # Recursive/Section Chunking + מטא-נתונים
│       │       ├── embeddings.py            # Dual-Mode Embeddings (API / Local)
│       │       ├── hybrid_search.py         # חיפוש היברידי Supabase pgvector + FTS (RRF)
│       │       ├── reranker.py              # Cross-Encoder Reranking + Compression
│       │       └── pipeline.py              # Multi-Query RAG + ציטוט מקורות מחייב
│       └── routers/
│           ├── portfolios.py                # תוספת /upload/preview ו-/upload/confirm (HITL)
│           ├── rag.py                       # /rag/documents, /rag/query, /rag/chat
│           ├── ml.py                        # /ml/predict/{portfolio_id}, /ml/sentiment
│           └── audit.py                     # /audit/logs, /audit/eval-summary
├── notebooks/                               # מחברות Colab GPU + PyTorch
│   ├── 01_pytorch_lstm_autoencoder_multimodal.ipynb
│   ├── 02_visual_document_understanding_ocr.ipynb
│   ├── 03_lora_peft_financial_hebrew.ipynb
│   └── 04_rag_evaluation_benchmark.ipynb
├── eval/
│   ├── golden_qa.json                       # 30–50 שאלות בוחן עם תשובות ייחוס ומקורות
│   ├── run_rag_eval.py                      # חישוב Recall@5, MRR, NDCG@5, Faithfulness
│   └── run_guardrail_eval.py                # בדיקת אחוז חסימת המלצות אסורות והזיות
└── frontend/src/components/
    ├── DocumentUploadHITLModal.jsx          # בקרה ואישור אנושי של טבלת אחזקות שחולצה
    ├── PortfolioRagChat.jsx                 # ממשק "שאל את התיק" + הצגת מקורות מצוטטים
    ├── SentimentAndRiskPanel.jsx            # תצוגת סנטימנט FinBERT, תנודתיות LSTM ואנומליות
    └── AiMonitorTab.jsx                     # דשבורד הערכת מודלים, RAG, עלות ו-Guardrails
```

---

## 6. תוכנית מימוש מדורגת ב-5 שלבים (Phased Implementation Roadmap)

כל שלב בנוי כיחידה שלמה, עצמאית ובדיקה שמוסיפה ערך מוצרי אמיתי שניתן להדגים מיד:

### שלב 1 — תשתית RAG היברידי + Cross-Encoder Reranking + צ'אט מסמכים (שבועות 5, 9–10) — הושלם ✅
* **בסיס נתונים:** הרצת SQL עבור `pgvector`, `financial_documents`, `document_chunks` ופונקציית `hybrid_search_chunks` עם RRF (`database/migrations/001_rag_hybrid_search.sql`).
* **Backend:** מימוש `backend/app/engine/rag/` (`ingestion`, `chunking`, `embeddings`, `hybrid_search`, `reranker`, `pipeline` עם Multi-Query ו-Contextual Compression) וחשיפת `/rag` בראוטר חדש (`backend/app/routers/rag.py`).
* **Frontend:** בניית `PortfolioRagChat.jsx` להעלאת דוחות PDF פיננסיים (כמו דוחות 10-K / דפי ETF) ושאילת שאלות עליהם עם צפייה במקורות המדויקים (`page_num`, `ticker`).
* **הערכה:** יצירת 4 מסמכי קורפוס (`eval/corpus/`), `eval/golden_qa.json` (30 שאלות עברית + אנגלית) וסקריפט `eval/run_rag_eval.py`.
* **תוצאות הערכה (30 שאלות, `reranker=cross_encoder`):**
  * `dense`: `Recall@5 = 1.0000`, `MRR@5 = 0.9122`, `NDCG@5 = 0.9339`
  * `lexical`: `Recall@5 = 0.0000`, `MRR@5 = 0.0000`, `NDCG@5 = 0.0000` *(ממצא: `websearch_to_tsquery('simple', ...)` מבצע AND קשיח על כל מילות השאלה כולל מילות יחס ללא הסרת stopwords)*
  * `hybrid`: `Recall@5 = 1.0000`, `MRR@5 = 0.9122`, `NDCG@5 = 0.9339`
  * `hybrid+rerank`: `Recall@5 = 0.9667`, `MRR@5 = 0.8428`, `NDCG@5 = 0.8737` *(ממצא: `ms-marco-MiniLM-L-6-v2` מאומן באנגלית בלבד ולכן בשאלות העברית ללא Multi-Query הוא מדורג מעט נמוך יותר מ-dense רב-לשוני)*
  * יצירה ו-Groundedness (`--generate 10` עם Multi-Query + Rerank): **`Mean Groundedness = 0.9000`**, **`Mean Answer Keyword Hit Rate = 0.9000`**.

### שלב 2 — למידה עמוקה ב-PyTorch + ניתוח סנטימנט ב-FinBERT (שבועות 1–6) — הושלם ✅
* **אימון ומחברת Colab:** נוצרה מחברת [01_pytorch_lstm_autoencoder_multimodal.ipynb](file:///c:/העברית/מדע המידע/portfolio-app/notebooks/01_pytorch_lstm_autoencoder_multimodal.ipynb) וסקריפט `backend/app/engine/ml/train_models.py`. אומנו והושוו 5 ארכיטקטורות על 12 נכסים (5 שנים, 14,100 חלונות, פיצול כרונולוגי 70/15/15 ללא דליפת מידע):
  * `Persistence Baseline`: `Test RMSE = 0.1130`, `MAE = 0.0746`, `Directional Acc = 51.84%`
  * `PyTorch MLP (BatchNorm + Dropout)`: `Test RMSE = 0.0938`, `MAE = 0.0621`, `Directional Acc = 65.82%`
  * `PyTorch 1D-CNN`: `Test RMSE = 0.0938`, `MAE = 0.0646`, `Directional Acc = 65.16%`
  * `PyTorch 2-Layer LSTM`: `Test RMSE = 0.0970` (**שיפור של +14.16% ב-RMSE מול Persistence**), `MAE = 0.0641`, `Directional Acc = 64.60%`
  * `MarketAutoencoder` (לא מפוקח): `Test ROC-AUC = 0.7146`, סף אחוזון 95 (`p95`) = `0.1326`
  * `MultimodalRiskNet` (LSTM + Autoencoder + FinBERT + Tabular + Sector `nn.Embedding`): `Test MAE = 0.266` (בסולם 0–100)
* **Backend ML & NLP:** משקולות `.pt` + חבילת `numpy_inference.npz` קלת-משקל (פועלת ב-Render מתחת ל-512 MB RAM בלי `torch`), מנוע `ProsusAI/finbert` ב-`sentiment.py` (עם גיבוי Google News RSS ו-Gemini לענן), וראוטר `/ml` (`POST /ml/predict/{portfolio_id}`, `GET /ml/metrics`) + מיגרציה `database/migrations/002_ml_predictions.sql`.
* **Frontend:** נוסף רכיב `SentimentAndRiskPanel.jsx` בתוך [PortfolioDetail.jsx](file:///c:/העברית/מדע המידע/portfolio-app/frontend/src/pages/PortfolioDetail.jsx) כולל 4 מדדי סיכום, טבלת אחזקות וטבלת בנצ'מרק אימות.

### שלב 3 — שדרוג עיבוד מסמכים (HITL + Visual Doc Parsing) וכוונון עדין ב-LoRA (שבועות 4, 6–8) — הושלם ✅
* **צנרת מסמכים + HITL:** שודרג [data_loader.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/data_loader.py) (`extract_pdf_markdown` עם `pdfplumber`/`fitz`, חישוב `confidence` לכל שורה ו-`preview_portfolio_file`), נוספו endpoints `POST /portfolios/{id}/upload/preview` ו-`POST /portfolios/{id}/upload/confirm` ב-[portfolios.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/routers/portfolios.py), ונבנה חלון אישור ותיקון אנושי [DocumentUploadHITLModal.jsx](file:///c:/העברית/מדע המידע/portfolio-app/frontend/src/components/DocumentUploadHITLModal.jsx) המשולב ב-[PortfolioDetail.jsx](file:///c:/העברית/מדע המידע/portfolio-app/frontend/src/pages/PortfolioDetail.jsx).
* **מחברות Colab (שבועות 4, 6, 8):**
  * [02_visual_document_understanding_ocr.ipynb](file:///c:/העברית/מדע המידע/portfolio-app/notebooks/02_visual_document_understanding_ocr.ipynb): יצירת דוחות ברוקר סינתטיים, זיהוי אזורי טבלה (YOLO) ובנצ'מרק דיוק חילוץ ברמת שדה (`Ticker`, `Quantity`, `Avg Price`).
  * [03_lora_peft_financial_hebrew.ipynb](file:///c:/העברית/מדע המידע/portfolio-app/notebooks/03_lora_peft_financial_hebrew.ipynb): צנרת כוונון עדין QLoRA/LoRA (`peft` + `trl` + `bitsandbytes`) ל-`Qwen/Qwen2.5-3B-Instruct` בעברית פיננסית תקנית + בודק ציות אוטומטי Base מול LoRA.

### שלב 4 — סוכנים עם כלים + שרת `FastMCP` + מעקות בטיחות וביקורת (שבועות 11–13)
* **Tool-Using Agents:** יצירת `agent_tools.py` וחיבור CrewAI ב-[ai_analysis.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/ai_analysis.py) לכלים אמיתיים (RAG, ML, FinBERT, סימולציית איזון).
* **שרת `FastMCP`:** כתיבת `backend/mcp_server.py` החושף Tools, Resources ו-Prompts תקניים לפי מפרט MCP (ניתן לחיבור ללקוח MCP חיצוני).
* **Guardrails & Audit:** מימוש `guardrails.py` (בדיקת פקודות השקעה אסורות, התאמה מספרית ל-`metrics.py` בסטייה של עד 1%, בדיקת דיסקליימר ושכתוב אוטומטי בכשל), שמירה ל-`ai_audit_logs` וראוטר `/audit`.
* **Frontend:** הוספת לשונית `AiMonitorTab.jsx` להצגת לוגי הביקורת, עלויות/זמני תגובה וציוני Guardrails.
* **תנאי סיום (DoD):** שרת FastMCP נבדק מול לקוח בדיקה, וסקריפט `eval/run_guardrail_eval.py` מדגים תפיסת הפרות ושכתוב מוצלח.

### שלב 5 — אינטגרציה, הערכה מלאה והכנה לפרזנטציית הגמר
* הרצת בדיקות End-to-End על כל הצנרת (העלאת מסמך עם HITL → חישוב ML+FinBERT → תחקור ב-RAG Chat → הרצת ניתוח סוכנים → מעבר Guardrails → יצוא PDF).
* וידוא פריסה ב-Render ו-Vercel (ניטור זיכרון < 350 MB ב-Render במצב `INFERENCE_MODE=cloud`).
* עדכון [HANDOVER (6).md](file:///c:/העברית/מדע המידע/portfolio-app/HANDOVER (6).md) והכנת תסריט הדגמה ותוצאות סופיות למצגת הגמר.

---

## 7. קריטריוני הערכה ומדדי הצלחה למצגת הגמר (Evaluation Checklist)

| רכיב מערכת | מדד הערכה (Metric) | יעד מטרה (Target) | אופן המדידה |
| :--- | :--- | :--- | :--- |
| **PyTorch Volatility (LSTM vs CNN vs MLP)** | Val RMSE / MAE / Directional Accuracy | שיפור של מעל 10% מול Persistence/MLP Baseline | `01_pytorch_lstm_autoencoder_multimodal.ipynb` |
| **Autoencoder Anomaly Detection** | ROC-AUC על אירועי קיצון היסטוריים (VIX > 30) | `AUROC >= 0.80` | `01_pytorch_lstm_autoencoder_multimodal.ipynb` |
| **FinBERT + Multimodal Risk Net** | כיסוי חדשות לתיק + יציבות ציון סיכון | כיסוי >= 85% מטיקרי S&P/ETF | `backend/app/engine/ml/sentiment.py` |
| **Visual Doc Parsing (שבועות 4, 6–7)** | Field-Level Extraction Accuracy (Ticker/Qty/Price) | `>= 92%` דיוק לפני תיקון HITL | `02_visual_document_understanding_ocr.ipynb` |
| **LoRA Fine-Tuning (שבוע 8)** | Compliance Pass-Rate & Format Score (Base vs LoRA) | שיפור מובהק בציות לכללי רגולציה ומבנה עברי | `03_lora_peft_financial_hebrew.ipynb` |
| **Hybrid RAG + Reranker (שבועות 9–10)** | `Recall@5`, `MRR`, `Faithfulness (Groundedness)` | `Recall@5 >= 0.85`, `Faithfulness >= 0.90` | `eval/run_rag_eval.py` על `golden_qa.json` |
| **Guardrails & Fact-Checking (שבוע 12)** | Violation Catch Rate (המלצות אסורות / סטייה מספרית) | `>= 95%` זיהוי הפרות יזומות | `eval/run_guardrail_eval.py` |
| **ביצועים ותשתית (שבועות 7, 13)** | P95 Latency, עלות לריצה, RAM ב-Render | RAM ב-Render `< 400 MB`, 0 קריסות OOM | `ai_audit_logs` + לוגי Render |

---

## 8. סיכונים ופתרונות (Risks & Mitigations)

1. **מגבלת זיכרון ב-Render (512 MB RAM):**
   * *הסיכון:* טעינת `torch`, `transformers` ומודלי שפה מקומיים תגרום לקריסת OOM בפרודקשן.
   * *הפתרון:* מצב `INFERENCE_MODE=cloud` בפרודקשן עם ONNX Runtime קל משקל למודלי ה-PyTorch המאומנים (`< 10 MB`), ו-Embeddings/Reranking/Sentiment דרך API עם Fallback חכם.
2. **השהיה ומכסות ב-Gemini Free Tier (15 RPM / 1,500 RPD):**
   * *הסיכון:* ריבוי קריאות סוכנים + Multi-Query RAG + Guardrail rewrite בניתוח אחד עלול לחרוג ממכסת לדקה.
   * *הפתרון:* איחוד כלי הסוכנים עם מטמון קצר-טווח, ריצה מדורגת או `tenacity` backoff, ותיעוד טוקנים וזמני המתנה ב-`ai_audit_logs`.
3. **כיבוי אוטומטי ומגבלות ב-Supabase Free Tier (500 MB DB):**
   * *הסיכון:* שמירת וקטורים מוגזמת וכיבוי בפרויקטים לא פעילים.
   * *הפתרון:* הגבלת גודל מסמך/מספר chunks למשתמש (עד ~100K שורות וקטור = פחות מ-150 MB), דחיסת טקסט, והמשך שימוש בבדיקת `/health` תקופתית.
4. **חסימות Rate Limit ב-`yfinance`:**
   * *הסיכון:* קבלת `429 Too Many Requests` בעת משיכת היסטוריה של 5 שנים למודל LSTM.
   * *הפתרון:* שמירה על `tenacity` retry + `threads=False` שכבר קיימים ב-[metrics.py](file:///c:/העברית/מדע המידע/portfolio-app/backend/app/engine/metrics.py), וקליטת dataset אימון סדור ב-Colab כ-Parquet/CSV לצורך רפרודוציביליות.
5. **שגיאות קידוד ועברית RTL ב-PDF, ב-OCR ובמודלים פתוחים:**
   * *הסיכון:* היפוך טקסט או תווים משובשים בדוחות או בחילוץ מ-PDF בעברית.
   * *הפתרון:* המשך שימוש ב-`python-bidi` בדוחות ה-PDF, דרישת UTF-8 מלאה בצנרת החילוץ והדגמה דו-לשונית (עברית + אנגלית) במחברת ה-LoRA.
