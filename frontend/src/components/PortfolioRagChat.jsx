import { useEffect, useState } from "react";
import { api } from "../api";
import { useLang } from "../i18n/LangContext";

function GroundednessBadge({ score, label }) {
  const pct = Math.round((score ?? 1) * 100);
  let bg = "#ffe5e5";
  let fg = "#a3002b";
  if (score >= 0.8) {
    bg = "#e0f7ec";
    fg = "#0b6b43";
  } else if (score >= 0.5) {
    bg = "#fff4db";
    fg = "#8a5a00";
  }
  return (
    <span
      style={{
        display: "inline-block",
        padding: "0.18rem 0.55rem",
        borderRadius: "999px",
        fontSize: "0.78rem",
        fontWeight: 600,
        backgroundColor: bg,
        color: fg,
      }}
    >
      {label}: {pct}%
    </span>
  );
}

export default function PortfolioRagChat({ token, portfolioId }) {
  const { t } = useLang();
  const [docs, setDocs] = useState([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [ticker, setTicker] = useState("");
  const [docType, setDocType] = useState("research");

  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [mode, setMode] = useState("hybrid");
  const [useMultiQuery, setUseMultiQuery] = useState(true);
  const [useRerank, setUseRerank] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadDocs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [portfolioId]);

  async function loadDocs() {
    setLoadingDocs(true);
    try {
      const list = await api.listRagDocuments(token, portfolioId);
      setDocs(Array.isArray(list) ? list : []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoadingDocs(false);
    }
  }

  async function handleUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    try {
      await api.uploadRagDocument(token, file, {
        portfolioId,
        ticker: ticker.trim() || undefined,
        docType,
      });
      setTicker("");
      await loadDocs();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleDelete(docId) {
    setError("");
    try {
      await api.deleteRagDocument(token, docId);
      await loadDocs();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAsk(e) {
    e.preventDefault();
    const q = question.trim();
    if (!q || asking) return;
    setError("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setQuestion("");
    setAsking(true);
    try {
      const res = await api.ragQuery(token, {
        question: q,
        portfolio_id: portfolioId,
        top_k: 5,
        mode,
        use_multi_query: useMultiQuery,
        use_rerank: useRerank,
      });
      setMessages((prev) => [...prev, { role: "assistant", data: res }]);
    } catch (err) {
      setError(err.message);
    } finally {
      setAsking(false);
    }
  }

  return (
    <section className="card" style={{ marginTop: "1.25rem" }}>
      <h2 style={{ marginBottom: "0.25rem" }}>{t("rag.title")}</h2>
      <p style={{ margin: "0 0 1rem", fontSize: "0.9rem", opacity: 0.8 }}>{t("rag.subtitle")}</p>

      {error && <p className="error">{error}</p>}

      {/* Document Upload & List */}
      <div
        style={{
          padding: "0.9rem",
          borderRadius: "8px",
          border: "1px solid var(--hairline, rgba(128,128,128,0.2))",
          marginBottom: "1rem",
        }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "0.6rem",
            alignItems: "center",
            marginBottom: "0.75rem",
          }}
        >
          <input
            type="text"
            value={ticker}
            onChange={(e) => setTicker(e.target.value)}
            placeholder={t("rag.tickerPlaceholder")}
            style={{ maxWidth: "200px", margin: 0 }}
            dir="ltr"
          />
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            aria-label={t("rag.docTypeLabel")}
            style={{ maxWidth: "210px", margin: 0 }}
          >
            <option value="research">{t("rag.docTypes.research")}</option>
            <option value="10k">{t("rag.docTypes.10k")}</option>
            <option value="etf_factsheet">{t("rag.docTypes.etf_factsheet")}</option>
            <option value="broker_statement">{t("rag.docTypes.broker_statement")}</option>
          </select>

          <label className="upload-button" style={{ margin: 0 }}>
            {uploading ? t("rag.uploading") : t("rag.uploadBtn")}
            <input
              type="file"
              accept=".pdf,.txt,.md"
              onChange={handleUpload}
              disabled={uploading}
              hidden
            />
          </label>
        </div>

        <strong style={{ fontSize: "0.85rem", display: "block", marginBottom: "0.4rem" }}>
          {t("rag.docsTitle")} ({docs.length})
        </strong>

        {loadingDocs ? (
          <p className="empty-state">{t("loading")}</p>
        ) : docs.length === 0 ? (
          <p className="empty-state" style={{ padding: "0.4rem 0", margin: 0 }}>
            {t("rag.noDocs")}
          </p>
        ) : (
          <table className="holdings-table" style={{ width: "100%" }}>
            <tbody>
              {docs.map((doc) => (
                <tr key={doc.id}>
                  <td style={{ fontWeight: 600 }}>{doc.title}</td>
                  <td dir="ltr">{doc.ticker || "—"}</td>
                  <td>{t(`rag.docTypes.${doc.doc_type}`) || doc.doc_type}</td>
                  <td>
                    {doc.metadata?.chunk_count ?? "—"} {t("rag.chunksLabel")}
                  </td>
                  <td style={{ textAlign: "end" }}>
                    <button
                      type="button"
                      className="link-button"
                      style={{ margin: 0, color: "var(--danger, #c62828)" }}
                      onClick={() => handleDelete(doc.id)}
                    >
                      {t("rag.deleteBtn")}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Chat Messages */}
      <div
        style={{
          minHeight: "140px",
          maxHeight: "420px",
          overflowY: "auto",
          padding: "0.75rem",
          borderRadius: "8px",
          border: "1px solid var(--hairline, rgba(128,128,128,0.2))",
          marginBottom: "0.85rem",
          display: "flex",
          flexDirection: "column",
          gap: "0.75rem",
        }}
      >
        {messages.length === 0 ? (
          <p className="empty-state" style={{ margin: "auto 0" }}>
            {t("rag.emptyChat")}
          </p>
        ) : (
          messages.map((msg, idx) =>
            msg.role === "user" ? (
              <div
                key={idx}
                style={{
                  alignSelf: "flex-start",
                  background: "var(--accent-soft, rgba(31,122,108,0.12))",
                  padding: "0.6rem 0.9rem",
                  borderRadius: "10px",
                  maxWidth: "85%",
                  fontWeight: 500,
                }}
              >
                {msg.text}
              </div>
            ) : (
              <div
                key={idx}
                style={{
                  alignSelf: "stretch",
                  background: "rgba(128,128,128,0.06)",
                  padding: "0.8rem 1rem",
                  borderRadius: "10px",
                  border: "1px solid var(--hairline, rgba(128,128,128,0.18))",
                }}
              >
                <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.6 }}>{msg.data.answer}</div>

                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    alignItems: "center",
                    gap: "0.6rem",
                    marginTop: "0.65rem",
                    fontSize: "0.8rem",
                  }}
                >
                  <GroundednessBadge
                    score={msg.data.groundedness}
                    label={t("rag.groundednessLabel")}
                  />
                  <span style={{ opacity: 0.75 }}>
                    {t("rag.rerankerLabel")}: {msg.data.reranker_used}
                  </span>
                  <span style={{ opacity: 0.75 }}>
                    {t("rag.latencyLabel")}: {msg.data.latency_ms}ms
                  </span>
                </div>

                {msg.data.warnings && msg.data.warnings.length > 0 && (
                  <ul style={{ margin: "0.45rem 0 0", paddingInlineStart: "1.2rem", color: "#b26a00", fontSize: "0.82rem" }}>
                    {msg.data.warnings.map((w, wIdx) => (
                      <li key={wIdx}>{w}</li>
                    ))}
                  </ul>
                )}

                {msg.data.sources && msg.data.sources.length > 0 && (
                  <details style={{ marginTop: "0.6rem", fontSize: "0.84rem" }}>
                    <summary style={{ cursor: "pointer", fontWeight: 600 }}>
                      {t("rag.sourcesTitle")} ({msg.data.sources.length})
                    </summary>
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.45rem", marginTop: "0.45rem" }}>
                      {msg.data.sources.map((src) => (
                        <div
                          key={src.n}
                          style={{
                            padding: "0.5rem 0.65rem",
                            borderRadius: "6px",
                            background: "rgba(128,128,128,0.07)",
                          }}
                        >
                          <div style={{ fontWeight: 600 }}>
                            [{src.n}] {src.source_name}
                            {src.ticker ? ` · ${src.ticker}` : ""} · {t("rag.pageLabel")} {src.page_num}
                            {src.section ? ` · ${src.section}` : ""}
                          </div>
                          <div style={{ opacity: 0.85, marginTop: "0.2rem", lineHeight: 1.45 }}>
                            {src.snippet}
                          </div>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            )
          )
        )}
      </div>

      {/* Query Form & Advanced Controls */}
      <form onSubmit={handleAsk}>
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "0.9rem",
            alignItems: "center",
            fontSize: "0.84rem",
            marginBottom: "0.6rem",
          }}
        >
          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", margin: 0 }}>
            <span>{t("rag.modeLabel")}:</span>
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value)}
              style={{ width: "auto", margin: 0, padding: "0.25rem 0.45rem" }}
            >
              <option value="hybrid">{t("rag.modes.hybrid")}</option>
              <option value="dense">{t("rag.modes.dense")}</option>
              <option value="lexical">{t("rag.modes.lexical")}</option>
            </select>
          </label>

          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", margin: 0, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={useMultiQuery}
              onChange={(e) => setUseMultiQuery(e.target.checked)}
              style={{ width: "auto", margin: 0 }}
            />
            {t("rag.multiQueryLabel")}
          </label>

          <label style={{ display: "flex", alignItems: "center", gap: "0.35rem", margin: 0, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={useRerank}
              onChange={(e) => setUseRerank(e.target.checked)}
              style={{ width: "auto", margin: 0 }}
            />
            {t("rag.rerankLabel")}
          </label>
        </div>

        <div style={{ display: "flex", gap: "0.6rem", alignItems: "flex-end" }}>
          <textarea
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={t("rag.askPlaceholder")}
            disabled={asking}
            style={{ flex: 1, margin: 0, resize: "vertical" }}
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            style={{ marginTop: 0, whiteSpace: "nowrap" }}
          >
            {asking ? t("rag.sending") : t("rag.sendBtn")}
          </button>
        </div>
      </form>
    </section>
  );
}
