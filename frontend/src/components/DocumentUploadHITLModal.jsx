import { useState } from "react";
import { useLang } from "../i18n/LangContext";

function ConfidenceBadge({ score }) {
  const pct = Math.round((score ?? 0) * 100);
  let bg = "rgba(185, 28, 28, 0.12)";
  let fg = "#b91c1c";
  if (score >= 0.8) {
    bg = "rgba(4, 120, 87, 0.12)";
    fg = "#047857";
  } else if (score >= 0.6) {
    bg = "rgba(180, 83, 9, 0.12)";
    fg = "#b45309";
  }
  return (
    <span
      style={{
        display: "inline-block",
        padding: "0.16rem 0.5rem",
        borderRadius: "6px",
        fontSize: "0.75rem",
        fontWeight: 600,
        fontFamily: "var(--font-mono)",
        backgroundColor: bg,
        color: fg,
      }}
      dir="ltr"
    >
      {pct}%
    </span>
  );
}

export default function DocumentUploadHITLModal({ preview, onConfirm, onCancel, saving }) {
  const { t } = useLang();
  const [rows, setRows] = useState(() =>
    (preview?.rows || []).map((r, i) => ({ ...r, _key: i }))
  );

  if (!preview) return null;

  function updateRow(idx, field, value) {
    setRows((prev) =>
      prev.map((r, i) => (i === idx ? { ...r, [field]: value } : r))
    );
  }

  function removeRow(idx) {
    setRows((prev) => prev.filter((_, i) => i !== idx));
  }

  function addRow() {
    setRows((prev) => [
      ...prev,
      {
        _key: Date.now(),
        ticker: "",
        quantity: 1,
        avg_price: 0,
        asset_type: "stock",
        confidence: 1.0,
        needs_review: false,
        notes: [],
      },
    ]);
  }

  function handleSave() {
    const cleaned = rows
      .filter((r) => String(r.ticker || "").trim() && Number(r.quantity) > 0)
      .map((r) => ({
        ticker: String(r.ticker).trim().toUpperCase(),
        quantity: Number(r.quantity),
        avg_price: Number(r.avg_price || 0),
        asset_type: r.asset_type || "stock",
        value_override: r.value_override ?? null,
      }));
    onConfirm(cleaned);
  }

  const hasUnresolved = (preview.summary?.unresolved_tickers || []).length > 0;

  return (
    <div
      role="dialog"
      aria-modal="true"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 1000,
        backgroundColor: "rgba(15, 23, 42, 0.62)",
        backdropFilter: "blur(4px)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "1.25rem",
      }}
    >
      <div
        className="card rag-panel"
        style={{
          width: "100%",
          maxWidth: "880px",
          maxHeight: "88vh",
          overflowY: "auto",
          margin: 0,
          background: "#ffffff",
          color: "#0f172a",
        }}
      >
        <div className="rag-header" style={{ marginBottom: "0.9rem" }}>
          <div>
            <div className="rag-eyebrow">{t("hitl.eyebrow")}</div>
            <h2 className="rag-title">{t("hitl.title")}</h2>
            <p className="rag-subtitle">
              {t("hitl.subtitle")} ({preview.filename} · {preview.extraction_method})
            </p>
          </div>
          <button
            type="button"
            className="rag-docs-toggle"
            onClick={onCancel}
            disabled={saving}
          >
            {t("hitl.cancelBtn")}
          </button>
        </div>

        {hasUnresolved && (
          <div
            style={{
              padding: "0.65rem 0.9rem",
              borderRadius: "8px",
              background: "rgba(180, 83, 9, 0.08)",
              border: "1px solid rgba(180, 83, 9, 0.25)",
              color: "#92400e",
              fontSize: "0.84rem",
              marginBottom: "0.9rem",
            }}
          >
            {t("hitl.unresolvedWarn")} ({preview.summary.unresolved_tickers.join(", ")})
          </div>
        )}

        <div style={{ overflowX: "auto", marginBottom: "0.9rem" }}>
          <table className="holdings-table" style={{ width: "100%" }}>
            <thead>
              <tr>
                <th>{t("hitl.colTicker")}</th>
                <th>{t("hitl.colQty")}</th>
                <th>{t("hitl.colPrice")}</th>
                <th>{t("hitl.colType")}</th>
                <th>{t("hitl.colConfidence")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r, idx) => (
                <tr key={r._key ?? idx}>
                  <td>
                    <input
                      type="text"
                      className="rag-input"
                      style={{ height: "34px", minWidth: "90px" }}
                      dir="ltr"
                      value={r.ticker}
                      onChange={(e) => updateRow(idx, "ticker", e.target.value)}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      className="rag-input"
                      style={{ height: "34px", minWidth: "80px" }}
                      dir="ltr"
                      value={r.quantity}
                      onChange={(e) => updateRow(idx, "quantity", e.target.value)}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      step="any"
                      className="rag-input"
                      style={{ height: "34px", minWidth: "90px" }}
                      dir="ltr"
                      value={r.avg_price}
                      onChange={(e) => updateRow(idx, "avg_price", e.target.value)}
                    />
                  </td>
                  <td>
                    <select
                      className="rag-select"
                      style={{ height: "34px", minWidth: "100px" }}
                      value={r.asset_type || "stock"}
                      onChange={(e) => updateRow(idx, "asset_type", e.target.value)}
                    >
                      <option value="stock">stock</option>
                      <option value="etf">etf</option>
                      <option value="bond_etf">bond_etf</option>
                      <option value="index">index</option>
                      <option value="crypto">crypto</option>
                      <option value="other">other</option>
                    </select>
                  </td>
                  <td>
                    <ConfidenceBadge score={r.confidence} />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="rag-doc-remove"
                      onClick={() => removeRow(idx)}
                      aria-label="Remove row"
                    >
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                        <line x1="18" y1="6" x2="6" y2="18" />
                        <line x1="6" y1="6" x2="18" y2="18" />
                      </svg>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {preview.markdown_preview && (
          <details className="rag-sources-details" style={{ marginBottom: "1rem" }}>
            <summary className="rag-sources-summary">{t("hitl.markdownToggle")}</summary>
            <pre
              style={{
                marginTop: "0.5rem",
                padding: "0.8rem",
                borderRadius: "8px",
                background: "#f8fafc",
                border: "1px solid #e2e8f0",
                fontSize: "0.78rem",
                maxHeight: "200px",
                overflowY: "auto",
                whiteSpace: "pre-wrap",
              }}
              dir="ltr"
            >
              {preview.markdown_preview}
            </pre>
          </details>
        )}

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
          <button type="button" className="rag-docs-toggle" onClick={addRow} disabled={saving}>
            {t("hitl.addRow")}
          </button>

          <div style={{ display: "flex", gap: "0.6rem" }}>
            <button type="button" className="rag-docs-toggle" onClick={onCancel} disabled={saving}>
              {t("hitl.cancelBtn")}
            </button>
            <button
              type="button"
              className="rag-send-btn"
              onClick={handleSave}
              disabled={saving || rows.length === 0}
            >
              {saving ? t("hitl.saving") : t("hitl.confirmBtn")}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
