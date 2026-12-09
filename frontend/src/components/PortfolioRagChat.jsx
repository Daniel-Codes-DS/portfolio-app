import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useLang } from "../i18n/LangContext";

function GroundednessBadge({ score, label }) {
  const pct = Math.round((score ?? 1) * 100);
  let bg = "rgba(220, 38, 38, 0.14)";
  let fg = "#b91c1c";
  let border = "rgba(220, 38, 38, 0.3)";
  if (score >= 0.8) {
    bg = "rgba(16, 185, 129, 0.14)";
    fg = "#047857";
    border = "rgba(16, 185, 129, 0.3)";
  } else if (score >= 0.5) {
    bg = "rgba(245, 158, 11, 0.16)";
    fg = "#92400e";
    border = "rgba(245, 158, 11, 0.35)";
  }
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "0.3rem",
        padding: "0.2rem 0.65rem",
        borderRadius: "999px",
        fontSize: "0.76rem",
        fontWeight: 600,
        backgroundColor: bg,
        color: fg,
        border: `1px solid ${border}`,
      }}
    >
      ✓ {label}: {pct}%
    </span>
  );
}

export default function PortfolioRagChat({ token, portfolioId }) {
  const { t } = useLang();
  const [docs, setDocs] = useState([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [showDocs, setShowDocs] = useState(true);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [ticker, setTicker] = useState("");
  const [docType, setDocType] = useState("research");

  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [mode, setMode] = useState("hybrid");
  const [useMultiQuery, setUseMultiQuery] = useState(true);
  const [useRerank, setUseRerank] = useState(true);
  const [error, setError] = useState("");
  const chatEndRef = useRef(null);

  useEffect(() => {
    loadDocs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [portfolioId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, asking]);

  async function loadDocs() {
    setLoadingDocs(true);
    try {
      const list = await api.listRagDocuments(token, portfolioId);
      const arr = Array.isArray(list) ? list : [];
      setDocs(arr);
      if (arr.length > 0) setShowDocs(false);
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

  async function submitQuestion(text) {
    const q = (text ?? question).trim();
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

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitQuestion();
    }
  }

  const starterPrompts = Array.isArray(t("rag.starterPrompts")) ? t("rag.starterPrompts") : [];

  return (
    <section
      className="card"
      style={{
        marginTop: "1.25rem",
        padding: "1.35rem 1.5rem",
        borderRadius: "14px",
      }}
    >
      {/* Header Row */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: "0.75rem",
          marginBottom: "1rem",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
          <div
            style={{
              width: "38px",
              height: "38px",
              borderRadius: "10px",
              background: "linear-gradient(135deg, #1f7a6c, #0ea5e9)",
              color: "#fff",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "1.15rem",
              flexShrink: 0,
            }}
          >
            💬
          </div>
          <div>
            <h2 style={{ margin: 0, fontSize: "1.15rem" }}>{t("rag.title")}</h2>
            <p style={{ margin: "0.15rem 0 0", fontSize: "0.86rem", opacity: 0.78 }}>
              {t("rag.subtitle")}
            </p>
          </div>
        </div>

        <button
          type="button"
          className="secondary"
          onClick={() => setShowDocs((v) => !v)}
          style={{
            marginTop: 0,
            fontSize: "0.84rem",
            padding: "0.45rem 0.85rem",
            borderRadius: "999px",
            display: "inline-flex",
            alignItems: "center",
            gap: "0.4rem",
          }}
        >
          <span>📄</span>
          <span>
            {t("rag.manageDocsBtn")} ({docs.length})
          </span>
          <span style={{ opacity: 0.65 }}>{showDocs ? "▴" : "▾"}</span>
        </button>
      </div>

      {error && <p className="error" style={{ marginBottom: "0.85rem" }}>{error}</p>}

      {/* Collapsible Document Management Drawer */}
      {showDocs && (
        <div
          style={{
            padding: "1rem",
            borderRadius: "12px",
            background: "rgba(128, 128, 128, 0.05)",
            border: "1px dashed var(--hairline, rgba(128,128,128,0.3))",
            marginBottom: "1rem",
          }}
        >
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "0.6rem",
              alignItems: "center",
              marginBottom: docs.length > 0 ? "0.85rem" : 0,
            }}
          >
            <input
              type="text"
              value={ticker}
              onChange={(e) => setTicker(e.target.value)}
              placeholder={t("rag.tickerPlaceholder")}
              style={{ maxWidth: "190px", margin: 0, borderRadius: "8px" }}
              dir="ltr"
            />
            <select
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              aria-label={t("rag.docTypeLabel")}
              style={{ maxWidth: "200px", margin: 0, borderRadius: "8px" }}
            >
              <option value="research">{t("rag.docTypes.research")}</option>
              <option value="10k">{t("rag.docTypes.10k")}</option>
              <option value="etf_factsheet">{t("rag.docTypes.etf_factsheet")}</option>
              <option value="broker_statement">{t("rag.docTypes.broker_statement")}</option>
            </select>

            <label
              className="upload-button"
              style={{
                margin: 0,
                borderRadius: "8px",
                padding: "0.52rem 0.95rem",
                fontSize: "0.86rem",
              }}
            >
              {uploading ? t("rag.uploading") : `⬆ ${t("rag.uploadBtn")}`}
              <input
                type="file"
                accept=".pdf,.txt,.md"
                onChange={handleUpload}
                disabled={uploading}
                hidden
              />
            </label>
          </div>

          {loadingDocs ? (
            <p className="empty-state" style={{ margin: "0.5rem 0 0" }}>{t("loading")}</p>
          ) : docs.length === 0 ? (
            <p className="empty-state" style={{ padding: "0.5rem 0 0", margin: 0, fontSize: "0.86rem" }}>
              {t("rag.noDocs")}
            </p>
          ) : (
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
              {docs.map((doc) => (
                <div
                  key={doc.id}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: "0.5rem",
                    padding: "0.35rem 0.7rem",
                    borderRadius: "999px",
                    fontSize: "0.82rem",
                    background: "var(--surface, #fff)",
                    border: "1px solid var(--hairline, rgba(128,128,128,0.25))",
                  }}
                >
                  <span style={{ fontWeight: 600 }}>{doc.title}</span>
                  {doc.ticker && (
                    <span
                      dir="ltr"
                      style={{
                        fontSize: "0.74rem",
                        padding: "0.08rem 0.4rem",
                        borderRadius: "6px",
                        background: "rgba(31, 122, 108, 0.12)",
                        color: "var(--accent, #1f7a6c)",
                        fontWeight: 600,
                      }}
                    >
                      {doc.ticker}
                    </span>
                  )}
                  <span style={{ opacity: 0.65, fontSize: "0.76rem" }}>
                    ({doc.metadata?.chunk_count ?? "—"} {t("rag.chunksLabel")})
                  </span>
                  <button
                    type="button"
                    onClick={() => handleDelete(doc.id)}
                    title={t("rag.deleteBtn")}
                    style={{
                      background: "none",
                      border: "none",
                      color: "var(--danger, #c62828)",
                      padding: "0 0.2rem",
                      margin: 0,
                      fontSize: "0.85rem",
                      cursor: "pointer",
                      lineHeight: 1,
                    }}
                  >
                    ✕
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Chat Conversation Area */}
      <div
        style={{
          minHeight: "190px",
          maxHeight: "440px",
          overflowY: "auto",
          padding: "1rem",
          borderRadius: "12px",
          background: "rgba(128, 128, 128, 0.04)",
          border: "1px solid var(--hairline, rgba(128,128,128,0.18))",
          marginBottom: "0.9rem",
          display: "flex",
          flexDirection: "column",
          gap: "0.85rem",
        }}
      >
        {messages.length === 0 ? (
          <div style={{ margin: "auto 0", textAlign: "center", padding: "0.75rem 0.5rem" }}>
            <p style={{ margin: "0 0 0.85rem", opacity: 0.75, fontSize: "0.92rem" }}>
              {t("rag.emptyChat")}
            </p>
            {starterPrompts.length > 0 && (
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  justifyContent: "center",
                  gap: "0.5rem",
                }}
              >
                {starterPrompts.map((promptText, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="secondary"
                    disabled={asking}
                    onClick={() => submitQuestion(promptText)}
                    style={{
                      marginTop: 0,
                      fontSize: "0.82rem",
                      fontWeight: 500,
                      padding: "0.42rem 0.8rem",
                      borderRadius: "999px",
                      opacity: 0.9,
                    }}
                  >
                    ✨ {promptText}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          messages.map((msg, idx) =>
            msg.role === "user" ? (
              <div
                key={idx}
                style={{
                  alignSelf: "flex-start",
                  background: "var(--accent, #1f7a6c)",
                  color: "#ffffff",
                  padding: "0.7rem 1rem",
                  borderRadius: "14px 14px 14px 4px",
                  maxWidth: "82%",
                  fontSize: "0.93rem",
                  lineHeight: 1.5,
                  boxShadow: "0 2px 8px rgba(0,0,0,0.08)",
                }}
              >
                {msg.text}
              </div>
            ) : (
              <div
                key={idx}
                style={{
                  alignSelf: "stretch",
                  background: "var(--surface, #ffffff)",
                  color: "var(--ink, inherit)",
                  padding: "1rem 1.15rem",
                  borderRadius: "14px",
                  border: "1px solid var(--hairline, rgba(128,128,128,0.2))",
                  boxShadow: "0 2px 10px rgba(0,0,0,0.04)",
                }}
              >
                <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.7, fontSize: "0.94rem" }}>
                  {msg.data.answer}
                </div>

                {/* Metadata & Groundedness Bar */}
                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    alignItems: "center",
                    gap: "0.65rem",
                    marginTop: "0.8rem",
                    paddingTop: "0.65rem",
                    borderTop: "1px solid var(--hairline, rgba(128,128,128,0.15))",
                    fontSize: "0.78rem",
                  }}
                >
                  <GroundednessBadge
                    score={msg.data.groundedness}
                    label={t("rag.groundednessLabel")}
                  />
                  <span style={{ opacity: 0.7 }}>
                    {t("rag.rerankerLabel")}: <strong>{msg.data.reranker_used}</strong>
                  </span>
                  <span style={{ opacity: 0.7 }}>
                    {t("rag.latencyLabel")}: <strong>{msg.data.latency_ms}ms</strong>
                  </span>
                </div>

                {msg.data.warnings && msg.data.warnings.length > 0 && (
                  <ul
                    style={{
                      margin: "0.5rem 0 0",
                      paddingInlineStart: "1.2rem",
                      color: "#b45309",
                      fontSize: "0.81rem",
                    }}
                  >
                    {msg.data.warnings.map((w, wIdx) => (
                      <li key={wIdx}>{w}</li>
                    ))}
                  </ul>
                )}

                {msg.data.sources && msg.data.sources.length > 0 && (
                  <details style={{ marginTop: "0.65rem", fontSize: "0.83rem" }}>
                    <summary style={{ cursor: "pointer", fontWeight: 600, opacity: 0.88 }}>
                      📚 {t("rag.sourcesTitle")} ({msg.data.sources.length})
                    </summary>
                    <div
                      style={{
                        display: "flex",
                        flexDirection: "column",
                        gap: "0.5rem",
                        marginTop: "0.55rem",
                      }}
                    >
                      {msg.data.sources.map((src) => (
                        <div
                          key={src.n}
                          style={{
                            padding: "0.6rem 0.8rem",
                            borderRadius: "8px",
                            background: "rgba(128, 128, 128, 0.06)",
                            borderInlineStart: "3px solid var(--accent, #1f7a6c)",
                          }}
                        >
                          <div style={{ fontWeight: 600, marginBottom: "0.2rem" }}>
                            [{src.n}] {src.source_name}
                            {src.ticker ? ` · ${src.ticker}` : ""} · {t("rag.pageLabel")} {src.page_num}
                            {src.section ? ` · ${src.section}` : ""}
                          </div>
                          <div style={{ opacity: 0.85, lineHeight: 1.5 }}>{src.snippet}</div>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            )
          )
        )}

        {asking && (
          <div
            style={{
              alignSelf: "flex-start",
              padding: "0.6rem 0.95rem",
              borderRadius: "12px",
              background: "rgba(128, 128, 128, 0.08)",
              fontSize: "0.86rem",
              opacity: 0.8,
            }}
          >
            ⏳ {t("rag.sending")}
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Modern Chat Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion();
        }}
      >
        <div
          style={{
            display: "flex",
            gap: "0.65rem",
            alignItems: "flex-end",
            padding: "0.55rem 0.65rem",
            borderRadius: "12px",
            border: "1.5px solid var(--hairline, rgba(128,128,128,0.3))",
            background: "var(--surface, #ffffff)",
          }}
        >
          <textarea
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t("rag.askPlaceholder")}
            disabled={asking}
            style={{
              flex: 1,
              margin: 0,
              border: "none",
              outline: "none",
              background: "transparent",
              resize: "none",
              fontSize: "0.94rem",
              lineHeight: 1.5,
              padding: "0.25rem 0.35rem",
              boxShadow: "none",
            }}
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            style={{
              marginTop: 0,
              borderRadius: "10px",
              padding: "0.6rem 1.15rem",
              whiteSpace: "nowrap",
              fontWeight: 600,
            }}
          >
            {asking ? "..." : `➤ ${t("rag.sendBtn")}`}
          </button>
        </div>

        {/* Footer Controls: Hint + Collapsible Advanced Retrieval Settings */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.5rem",
            marginTop: "0.45rem",
            fontSize: "0.78rem",
          }}
        >
          <span style={{ opacity: 0.6 }}>{t("rag.enterHint")}</span>

          <button
            type="button"
            className="link-button"
            onClick={() => setShowAdvanced((v) => !v)}
            style={{ margin: 0, padding: 0, fontSize: "0.8rem", textDecoration: "none" }}
          >
            ⚙️ {t("rag.advancedLabel")} {showAdvanced ? "▴" : "▾"}
          </button>
        </div>

        {showAdvanced && (
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: "1rem",
              alignItems: "center",
              marginTop: "0.55rem",
              padding: "0.65rem 0.85rem",
              borderRadius: "10px",
              background: "rgba(128, 128, 128, 0.06)",
              fontSize: "0.83rem",
            }}
          >
            <label style={{ display: "flex", alignItems: "center", gap: "0.4rem", margin: 0 }}>
              <span>{t("rag.modeLabel")}:</span>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                style={{ width: "auto", margin: 0, padding: "0.25rem 0.5rem", borderRadius: "6px" }}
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
        )}
      </form>
    </section>
  );
}
