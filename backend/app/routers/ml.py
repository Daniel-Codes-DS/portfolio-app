"""FastAPI router for Phase 2 Deep Learning (PyTorch LSTM/Autoencoder/Multimodal) & FinBERT Sentiment."""

import logging
import time
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException

from app.auth import get_current_user
from app.db import get_supabase
from app.engine.ml.inference import load_eval_metrics, predict_ticker_ml
from app.engine.ml.sentiment import analyze_ticker_sentiment
from app.rate_limit import check_and_record

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ml", tags=["ml"])

_MAX_HOLDINGS_PER_RUN = 15


def _verify_portfolio(supabase, portfolio_id: str, user_id: str):
    resp = (
        supabase.table("portfolios")
        .select("*")
        .eq("id", portfolio_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not resp.data:
        raise HTTPException(404, "Portfolio not found")
    return resp.data[0]


@router.get("/metrics")
def get_ml_model_metrics(user=Depends(get_current_user)):
    """Return offline PyTorch benchmark metrics (MLP vs 1D-CNN vs LSTM, Autoencoder AUROC, Multimodal MAE)."""
    return load_eval_metrics()


@router.post("/predict/{portfolio_id}")
def predict_portfolio_ml(portfolio_id: str, user=Depends(get_current_user)):
    """Run PyTorch LSTM volatility + Autoencoder anomaly + FinBERT sentiment + Multimodal RiskNet."""
    check_and_record(
        user_id=user["id"],
        key="ml_predict",
        max_per_hour=20,
        min_seconds_between=5,
    )

    t0 = time.perf_counter()
    supabase = get_supabase()
    _verify_portfolio(supabase, portfolio_id, user["id"])

    holdings_resp = (
        supabase.table("holdings")
        .select("*")
        .eq("portfolio_id", portfolio_id)
        .execute()
    )
    holdings = holdings_resp.data or []
    if not holdings:
        raise HTTPException(400, "No holdings found in this portfolio")

    # Deduplicate tickers and estimate weights from quantity * avg_price
    ticker_weights: Dict[str, float] = {}
    ticker_types: Dict[str, str] = {}
    for h in holdings:
        sym = str(h.get("ticker", "")).strip().upper()
        if not sym:
            continue
        est_val = float(h.get("value_override") or (float(h.get("quantity") or 0) * float(h.get("avg_price") or 0)) or 1.0)
        ticker_weights[sym] = ticker_weights.get(sym, 0.0) + max(est_val, 0.0)
        if sym not in ticker_types:
            ticker_types[sym] = str(h.get("asset_type") or "")

    sorted_tickers = sorted(ticker_weights.items(), key=lambda kv: kv[1], reverse=True)[:_MAX_HOLDINGS_PER_RUN]
    total_w = sum(v for _, v in sorted_tickers) or 1.0

    per_ticker: List[Dict] = []
    db_rows: List[Dict] = []

    for sym, raw_val in sorted_tickers:
        weight = raw_val / total_w
        asset_type = ticker_types.get(sym, "")
        sector_hint = "ETF / Index" if asset_type in ("etf", "index") else ("Fixed Income" if "bond" in asset_type else None)

        sent = analyze_ticker_sentiment(sym, max_items=5)
        ml = predict_ticker_ml(sym, sector=sector_hint, sentiment_info=sent)

        row = {
            "ticker": sym,
            "weight": round(weight, 4),
            "predicted_vol_30d": ml.get("predicted_vol_30d"),
            "current_vol_20d": ml.get("current_vol_20d"),
            "anomaly_score": ml.get("anomaly_score"),
            "anomaly_threshold": ml.get("anomaly_threshold"),
            "is_anomaly": ml.get("is_anomaly", False),
            "multimodal_risk_score": ml.get("multimodal_risk_score"),
            "regime": ml.get("regime", "Unavailable"),
            "sentiment_score": sent.get("sentiment_score", 0.0),
            "sentiment_label": sent.get("sentiment_label", "neutral"),
            "headlines_count": sent.get("headlines_count", 0),
            "top_headline": sent.get("top_headline"),
            "sentiment_model": sent.get("model_used"),
        }
        per_ticker.append(row)

        if ml.get("available"):
            db_rows.append(
                {
                    "user_id": user["id"],
                    "portfolio_id": portfolio_id,
                    "ticker": sym,
                    "model_name": "multimodal_v1",
                    "predicted_vol_30d": ml.get("predicted_vol_30d"),
                    "anomaly_score": ml.get("anomaly_score"),
                    "sentiment_score": sent.get("sentiment_score"),
                    "sentiment_label": sent.get("sentiment_label"),
                    "multimodal_risk_score": ml.get("multimodal_risk_score"),
                    "model_version": "v1.0",
                }
            )

    # Best-effort persistence (does not break UI if Migration 002 hasn't been run yet)
    persisted = False
    if db_rows:
        try:
            supabase.table("ml_predictions").insert(db_rows).execute()
            persisted = True
        except Exception as exc:
            logger.warning("Skipping ml_predictions DB insert (run 002_ml_predictions.sql): %s", exc)

    valid_vol = [r for r in per_ticker if r["predicted_vol_30d"] is not None]
    w_vol = sum(r["weight"] for r in valid_vol) or 1.0
    port_pred_vol = round(sum(r["predicted_vol_30d"] * r["weight"] for r in valid_vol) / w_vol, 4) if valid_vol else None

    valid_mm = [r for r in per_ticker if r["multimodal_risk_score"] is not None]
    w_mm = sum(r["weight"] for r in valid_mm) or 1.0
    port_mm_score = round(sum(r["multimodal_risk_score"] * r["weight"] for r in valid_mm) / w_mm, 1) if valid_mm else None

    port_sentiment = round(sum(r["sentiment_score"] * r["weight"] for r in per_ticker), 3)
    anomaly_count = sum(1 for r in per_ticker if r["is_anomaly"])

    return {
        "portfolio_id": portfolio_id,
        "summary": {
            "predicted_vol_30d": port_pred_vol,
            "portfolio_sentiment_score": port_sentiment,
            "portfolio_sentiment_label": "positive" if port_sentiment > 0.12 else ("negative" if port_sentiment < -0.12 else "neutral"),
            "anomaly_count": anomaly_count,
            "total_analyzed": len(per_ticker),
            "multimodal_risk_score": port_mm_score,
        },
        "holdings": per_ticker,
        "persisted_to_db": persisted,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
    }
