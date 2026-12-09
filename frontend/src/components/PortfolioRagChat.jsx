import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useLang } from "../i18n/LangContext";

function IconDoc({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="8" y1="13" x2="16" y2="13" />
      <line x1="8" y1="17" x2="13" y2="17" />
    </svg>
  );
}

function IconUpload({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="17 8 12 3 7 8" />
      <line x1="12" y1="3" x2="12" y2="15" />
    </svg>
  );
}

function IconSend({ size = 15 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <line x1="22" y1="2" x2="11" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  );
}

function IconSliders({ size = 14 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      <line x1="4" y1="21" x2="4" y2="14" />
      <line x1="4" y1="10" x2="4" y2="3" />
      <line x1="12" y1="21" x2="12" y2="12" />
      <line x1="12" y1="8" x2="12" y2="3" />
      <line x1="20" y1="21" x2="20" y2="16" />
      <line x1="20" y1="12" x2="20" y2="3" />
      <line x1="1" y1="14" x2="7" y2="14" />
      <line x1="9" y1="8" x2="15" y2="8" />
      <line x1="17" y1="16" x2="23" y2="16" />
    </svg>
  );
}

function IconChevron({ open, size = 14 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{ transform: open ? "rotate(180deg)" : "none", transition: "transform 0.15s ease" }}
    >
      <polyline points="6 9 12 15 18 9" />
    </svg>
  );
}

function GroundednessBadge({ score, label }) {
  const pct = Math.round((score ?? 1) * 100);
  let bg = "rgba(185, 28, 28, 0.1)";
  let fg = "#b91c1c";
  let border = "rgba(185, 28, 28, 0.25)";
  if (score >= 0.8) {
    bg = "rgba(4, 120, 87, 0.1)";
    fg = "#047857";
    border = "rgba(4, 120, 87, 0.25)";
  } else if (score >= 0.5) {
    bg = "rgba(180, 83, 9, 0.1)";
    fg = "#b45309";
    border = "rgba(180, 83, 9, 0.25)";
  }
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        padding: "0.18rem 0.58rem",
        borderRadius: "6px",
        fontSize: "0.75rem",
        fontWeight: 600,
        fontFamily: "var(--font-mono)",
        backgroundColor: bg,
        color: fg,
        border: `1px solid ${border}`,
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
    <section className="card rag-panel">
      {/* Institutional Header */}
      <div className="rag-header">
        <div className="rag-header-main">
          <div className="rag-icon-badge" aria-hidden="true">
            <IconDoc size={18} />
          </div>
          <div>
            <div className="rag-eyebrow">DOCUMENT INTELLIGENCE · HYBRID RAG</div>
            <h2 className="rag-title">{t("rag.title")}</h2>
            <p className="rag-subtitle">{t("rag.subtitle")}</p>
          </div>
        </div>

        <button
          type="button"
          className="rag-docs-toggle"
          onClick={() => setShowDocs((v) => !v)}
        >
          <IconDoc size={15} />
          <span>{t("rag.manageDocsBtn")}</span>
          <span className="rag-count-pill">{docs.length}</span>
          <IconChevron open={showDocs} />
        </button>
      </div>

      {error && <p className="error" style={{ marginBottom: "0.9rem" }}>{error}</p>}

      {/* Collapsible Document Management Bar */}
      {showDocs && (
        <div className="rag-docs-drawer">
          <div className="rag-upload-grid">
            <input
              type="text"
              className="rag-input"
              value={ticker}
              onChange={(e) => setTicker(e.target.value)}
              placeholder={t("rag.tickerPlaceholder")}
              dir="ltr"
            />
            <select
              className="rag-select"
              value={docType}
              onChange={(e) => setDocType(e.target.value)}
              aria-label={t("rag.docTypeLabel")}
            >
              <option value="research">{t("rag.docTypes.research")}</option>
              <option value="10k">{t("rag.docTypes.10k")}</option>
              <option value="etf_factsheet">{t("rag.docTypes.etf_factsheet")}</option>
              <option value="broker_statement">{t("rag.docTypes.broker_statement")}</option>
            </select>

            <label className="rag-upload-btn">
              <IconUpload />
              <span>{uploading ? t("rag.uploading") : t("rag.uploadBtn")}</span>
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
            <p className="rag-empty-docs">{t("loading")}</p>
          ) : docs.length === 0 ? (
            <p className="rag-empty-docs">{t("rag.noDocs")}</p>
          ) : (
            <div className="rag-doc-chips">
              {docs.map((doc) => (
                <div key={doc.id} className="rag-doc-chip">
                  <IconDoc size={13} />
                  <span style={{ fontWeight: 600 }}>{doc.title}</span>
                  {doc.ticker && (
                    <span className="rag-doc-ticker" dir="ltr">
                      {doc.ticker}
                    </span>
                  )}
                  <span style={{ opacity: 0.65, fontSize: "0.75rem" }}>
                    {doc.metadata?.chunk_count ?? "—"} {t("rag.chunksLabel")}
                  </span>
                  <button
                    type="button"
                    className="rag-doc-remove"
                    onClick={() => handleDelete(doc.id)}
                    title={t("rag.deleteBtn")}
                    aria-label={t("rag.deleteBtn")}
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                      <line x1="18" y1="6" x2="6" y2="18" />
                      <line x1="6" y1="6" x2="18" y2="18" />
                    </svg>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Conversation Thread */}
      <div className="rag-thread">
        {messages.length === 0 ? (
          <div className="rag-empty-state">
            <p className="rag-empty-title">{t("rag.emptyChat")}</p>
            {starterPrompts.length > 0 && (
              <div className="rag-starter-grid">
                {starterPrompts.map((promptText, idx) => (
                  <button
                    key={idx}
                    type="button"
                    className="rag-starter-card"
                    disabled={asking}
                    onClick={() => submitQuestion(promptText)}
                  >
                    <span>{promptText}</span>
                    <span style={{ opacity: 0.45, flexShrink: 0 }} aria-hidden="true">↗</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          messages.map((msg, idx) =>
            msg.role === "user" ? (
              <div key={idx} className="rag-msg-user">
                {msg.text}
              </div>
            ) : (
              <div key={idx} className="rag-msg-assistant">
                <div className="rag-msg-body">{msg.data.answer}</div>

                <div className="rag-msg-meta">
                  <GroundednessBadge
                    score={msg.data.groundedness}
                    label={t("rag.groundednessLabel")}
                  />
                  <span>
                    {t("rag.rerankerLabel")}: <strong>{msg.data.reranker_used}</strong>
                  </span>
                  <span>
                    {t("rag.latencyLabel")}: <strong>{msg.data.latency_ms} ms</strong>
                  </span>
                </div>

                {msg.data.warnings && msg.data.warnings.length > 0 && (
                  <ul
                    style={{
                      margin: "0.5rem 0 0",
                      paddingInlineStart: "1.2rem",
                      color: "#b45309",
                      fontSize: "0.8rem",
                    }}
                  >
                    {msg.data.warnings.map((w, wIdx) => (
                      <li key={wIdx}>{w}</li>
                    ))}
                  </ul>
                )}

                {msg.data.sources && msg.data.sources.length > 0 && (
                  <details className="rag-sources-details">
                    <summary className="rag-sources-summary">
                      <IconDoc size={14} />
                      <span>
                        {t("rag.sourcesTitle")} ({msg.data.sources.length})
                      </span>
                    </summary>
                    <div>
                      {msg.data.sources.map((src) => (
                        <div key={src.n} className="rag-source-item">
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
              padding: "0.55rem 0.9rem",
              borderRadius: "8px",
              background: "rgba(100, 116, 139, 0.1)",
              fontSize: "0.85rem",
              opacity: 0.85,
            }}
          >
            {t("rag.sending")}
          </div>
        )}
        <div ref={chatEndRef} />
      </div>

      {/* Unified Query Composer */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          submitQuestion();
        }}
      >
        <div className="rag-composer">
          <textarea
            className="rag-textarea"
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t("rag.askPlaceholder")}
            disabled={asking}
          />
          <button
            type="submit"
            className="rag-send-btn"
            disabled={asking || !question.trim()}
          >
            <IconSend />
            <span>{asking ? "..." : t("rag.sendBtn")}</span>
          </button>
        </div>

        <div className="rag-composer-footer">
          <span>{t("rag.enterHint")}</span>
          <button
            type="button"
            className="rag-adv-toggle"
            onClick={() => setShowAdvanced((v) => !v)}
          >
            <IconSliders />
            <span>{t("rag.advancedLabel")}</span>
            <IconChevron open={showAdvanced} size={13} />
          </button>
        </div>

        {showAdvanced && (
          <div className="rag-adv-bar">
            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.45rem", margin: 0 }}>
              <span>{t("rag.modeLabel")}:</span>
              <select
                className="rag-select"
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                style={{ width: "auto", height: "32px", fontSize: "0.82rem" }}
              >
                <option value="hybrid">{t("rag.modes.hybrid")}</option>
                <option value="dense">{t("rag.modes.dense")}</option>
                <option value="lexical">{t("rag.modes.lexical")}</option>
              </select>
            </label>

            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem", margin: 0, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={useMultiQuery}
                onChange={(e) => setUseMultiQuery(e.target.checked)}
                style={{ width: "auto", margin: 0 }}
              />
              {t("rag.multiQueryLabel")}
            </label>

            <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem", margin: 0, cursor: "pointer" }}>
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
