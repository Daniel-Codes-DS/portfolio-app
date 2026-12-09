import { useEffect, useState } from "react";
import { api } from "../api";
import { useLang } from "../i18n/LangContext";

function IconCpu({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
      <rect x="4" y="4" width="16" height="16" rx="2" />
      <rect x="9" y="9" width="6" height="6" />
      <line x1="9" y1="1" x2="9" y2="4" />
      <line x1="15" y1="1" x2="15" y2="4" />
      <line x1="9" y1="20" x2="9" y2="23" />
      <line x1="15" y1="20" x2="15" y2="23" />
      <line x1="20" y1="9" x2="23" y2="9" />
      <line x1="20" y1="14" x2="23" y2="14" />
      <line x1="1" y1="9" x2="4" y2="9" />
      <line x1="1" y1="14" x2="4" y2="14" />
    </svg>
  );
}

function SentimentPill({ label, score, t }) {
  let bg = "rgba(100, 116, 139, 0.14)";
  let fg = "#475569";
  if (label === "positive") {
    bg = "rgba(4, 120, 87, 0.14)";
    fg = "#047857";
  } else if (label === "negative") {
    bg = "rgba(185, 28, 28, 0.14)";
    fg = "#b91c1c";
  }
  const text = t(`ml.${label}`) || label;
  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "0.3rem",
        padding: "0.18rem 0.55rem",
        borderRadius: "6px",
        fontSize: "0.76rem",
        fontWeight: 600,
        backgroundColor: bg,
        color: fg,
        whiteSpace: "nowrap",
      }}
    >
      <span>{text}</span>
      <span dir="ltr" style={{ fontFamily: "var(--font-mono)" }}>
        ({score >= 0 ? "+" : ""}{(score ?? 0).toFixed(2)})
      </span>
    </span>
  );
}

export default function SentimentAndRiskPanel({ token, portfolioId, holdingsCount = 0, onMlResult }) {
  const { t } = useLang();
  const [result, setResult] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getMlModelMetrics(token)
      .then((m) => setMetrics(m))
      .catch(() => {});
  }, [token]);

  async function handleRun() {
    if (running || holdingsCount === 0) return;
    setRunning(true);
    setError("");
    try {
      const data = await api.runMlPredictions(token, portfolioId);
      setResult(data);
      if (onMlResult) onMlResult(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  }

  const vb = metrics?.volatility_benchmark;

  return (
    <section className="card rag-panel" style={{ marginTop: "1.25rem" }}>
      <div className="rag-header">
        <div className="rag-header-main">
          <div className="rag-icon-badge" aria-hidden="true">
            <IconCpu size={18} />
          </div>
          <div>
            <div className="rag-eyebrow">{t("ml.eyebrow")}</div>
            <h2 className="rag-title">{t("ml.title")}</h2>
            <p className="rag-subtitle">{t("ml.subtitle")}</p>
          </div>
        </div>

        <button
          type="button"
          className="rag-send-btn"
          onClick={handleRun}
          disabled={running || holdingsCount === 0}
        >
          {running ? t("ml.running") : t("ml.runBtn")}
        </button>
      </div>

      {error && <p className="error" style={{ marginBottom: "0.9rem" }}>{error}</p>}

      {!result ? (
        <div className="rag-docs-drawer" style={{ marginBottom: vb ? "1rem" : 0 }}>
          <p className="rag-empty-docs" style={{ margin: 0 }}>{t("ml.emptyState")}</p>
        </div>
      ) : (
        <>
          {/* 4 Summary KPI Tiles */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
              gap: "0.85rem",
              marginBottom: "1.1rem",
            }}
          >
            <div className="rag-docs-drawer" style={{ margin: 0 }}>
              <div style={{ fontSize: "0.74rem", fontWeight: 600, opacity: 0.72, marginBottom: "0.3rem" }}>
                {t("ml.kpiVol")}
              </div>
              <div style={{ fontSize: "1.45rem", fontWeight: 700, fontFamily: "var(--font-mono)" }} dir="ltr">
                {result.summary.predicted_vol_30d != null
                  ? `${(result.summary.predicted_vol_30d * 100).toFixed(1)}%`
                  : "—"}
              </div>
            </div>

            <div className="rag-docs-drawer" style={{ margin: 0 }}>
              <div style={{ fontSize: "0.74rem", fontWeight: 600, opacity: 0.72, marginBottom: "0.35rem" }}>
                {t("ml.kpiSentiment")}
              </div>
              <SentimentPill
                label={result.summary.portfolio_sentiment_label}
                score={result.summary.portfolio_sentiment_score}
                t={t}
              />
            </div>

            <div className="rag-docs-drawer" style={{ margin: 0 }}>
              <div style={{ fontSize: "0.74rem", fontWeight: 600, opacity: 0.72, marginBottom: "0.3rem" }}>
                {t("ml.kpiAnomalies")}
              </div>
              <div
                style={{
                  fontSize: "1.45rem",
                  fontWeight: 700,
                  fontFamily: "var(--font-mono)",
                  color: result.summary.anomaly_count > 0 ? "#b91c1c" : "#047857",
                }}
                dir="ltr"
              >
                {result.summary.anomaly_count} / {result.summary.total_analyzed}
              </div>
            </div>

            <div className="rag-docs-drawer" style={{ margin: 0 }}>
              <div style={{ fontSize: "0.74rem", fontWeight: 600, opacity: 0.72, marginBottom: "0.3rem" }}>
                {t("ml.kpiMultimodal")}
              </div>
              <div style={{ fontSize: "1.45rem", fontWeight: 700, fontFamily: "var(--font-mono)" }} dir="ltr">
                {result.summary.multimodal_risk_score != null
                  ? `${result.summary.multimodal_risk_score} / 100`
                  : "—"}
              </div>
            </div>
          </div>

          {/* Per-Holding Deep Learning & FinBERT Table */}
          <div style={{ overflowX: "auto", marginBottom: "1rem" }}>
            <table className="holdings-table" style={{ width: "100%" }}>
              <thead>
                <tr>
                  <th>{t("ml.colTicker")}</th>
                  <th>{t("ml.colPredVol")}</th>
                  <th>{t("ml.colAnomaly")}</th>
                  <th>{t("ml.colSentiment")}</th>
                  <th>{t("ml.colMultimodal")}</th>
                  <th>{t("ml.colHeadline")}</th>
                </tr>
              </thead>
              <tbody>
                {result.holdings.map((h) => (
                  <tr key={h.ticker}>
                    <td style={{ fontWeight: 700, fontFamily: "var(--font-mono)" }} dir="ltr">
                      {h.ticker}
                    </td>
                    <td style={{ fontFamily: "var(--font-mono)" }} dir="ltr">
                      {h.predicted_vol_30d != null ? `${(h.predicted_vol_30d * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td>
                      <span
                        style={{
                          display: "inline-block",
                          padding: "0.16rem 0.5rem",
                          borderRadius: "6px",
                          fontSize: "0.75rem",
                          fontWeight: 600,
                          backgroundColor: h.is_anomaly ? "rgba(185,28,28,0.14)" : "rgba(4,120,87,0.12)",
                          color: h.is_anomaly ? "#b91c1c" : "#047857",
                        }}
                      >
                        {h.is_anomaly ? t("ml.anomalyAlert") : t("ml.normal")}
                      </span>
                    </td>
                    <td>
                      <SentimentPill label={h.sentiment_label} score={h.sentiment_score} t={t} />
                    </td>
                    <td style={{ fontFamily: "var(--font-mono)", fontWeight: 600 }} dir="ltr">
                      {h.multimodal_risk_score != null ? `${h.multimodal_risk_score}` : "—"}
                    </td>
                    <td style={{ fontSize: "0.82rem", maxWidth: "320px", opacity: 0.85 }}>
                      {h.top_headline || "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Collapsible Offline PyTorch Benchmark Table */}
      {vb && (
        <details className="rag-sources-details">
          <summary className="rag-sources-summary">
            <span>{t("ml.benchmarkTitle")}</span>
          </summary>
          <div style={{ overflowX: "auto", marginTop: "0.6rem" }}>
            <table className="holdings-table" style={{ width: "100%", fontSize: "0.84rem" }}>
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Test RMSE</th>
                  <th>Test MAE</th>
                  <th>Directional Accuracy</th>
                </tr>
              </thead>
              <tbody>
                {[
                  ["Persistence Baseline", vb.persistence_baseline],
                  ["PyTorch MLP (BatchNorm + Dropout)", vb.mlp],
                  ["PyTorch 1D-CNN", vb.cnn_1d],
                  ["PyTorch 2-Layer LSTM", vb.lstm],
                ].map(([name, m]) => (
                  <tr key={name}>
                    <td style={{ fontWeight: 600 }}>{name}</td>
                    <td dir="ltr" style={{ fontFamily: "var(--font-mono)" }}>{m?.rmse}</td>
                    <td dir="ltr" style={{ fontFamily: "var(--font-mono)" }}>{m?.mae}</td>
                    <td dir="ltr" style={{ fontFamily: "var(--font-mono)" }}>
                      {m?.directional_accuracy != null ? `${(m.directional_accuracy * 100).toFixed(1)}%` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div style={{ marginTop: "0.5rem", fontSize: "0.8rem", opacity: 0.78 }} dir="ltr">
              Autoencoder Test ROC-AUC: <strong>{metrics?.autoencoder?.test_roc_auc}</strong> ·
              MultimodalRiskNet Test MAE (0-100): <strong>{metrics?.multimodal_risk_net?.test_mae_0_to_100}</strong> ·
              LSTM RMSE vs Persistence: <strong>+{vb.lstm_vs_persistence_rmse_gain_pct}%</strong>
            </div>
          </div>
        </details>
      )}
    </section>
  );
}
