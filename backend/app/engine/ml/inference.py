"""
Lightweight inference engine executing trained PyTorch weights (LSTM, Autoencoder,
MultimodalRiskNet) in pure NumPy so both local CPU and Render 512MB RAM cloud run
identically with < 2MB memory overhead.
"""

from functools import lru_cache
import json
import logging
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import yfinance as yf
from tenacity import retry, stop_after_attempt, wait_exponential

from app.engine.ml.features import extract_latest_window, map_sector_idx

logger = logging.getLogger(__name__)
WEIGHTS_DIR = Path(__file__).resolve().parent / "weights"
NPZ_PATH = WEIGHTS_DIR / "numpy_inference.npz"
METRICS_PATH = WEIGHTS_DIR / "eval_metrics.json"


def _sigmoid(x: np.ndarray) -> np.ndarray:
    x_clip = np.clip(x, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x_clip))


def _softplus(x: np.ndarray) -> np.ndarray:
    return np.log1p(np.exp(np.clip(x, -40.0, 40.0)))


def _relu(x: np.ndarray) -> np.ndarray:
    return np.maximum(0.0, x)


@lru_cache(maxsize=1)
def _load_bundle() -> Dict[str, np.ndarray]:
    if not NPZ_PATH.exists():
        raise FileNotFoundError(
            f"Trained ML weights not found at {NPZ_PATH}. Run `python -m app.engine.ml.train_models`."
        )
    data = np.load(NPZ_PATH)
    return {k: data[k] for k in data.files}


def load_eval_metrics() -> Dict:
    if not METRICS_PATH.exists():
        return {}
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


def _lstm_layer_forward(
    x_seq: np.ndarray,
    w_ih: np.ndarray,
    w_hh: np.ndarray,
    b_ih: np.ndarray,
    b_hh: np.ndarray,
) -> np.ndarray:
    """Exact PyTorch nn.LSTM single-layer forward pass in NumPy. x_seq: (T, D)."""
    T = x_seq.shape[0]
    H = w_hh.shape[1]
    h = np.zeros(H, dtype=np.float32)
    c = np.zeros(H, dtype=np.float32)
    outs = np.zeros((T, H), dtype=np.float32)
    b = b_ih + b_hh

    for t in range(T):
        gates = x_seq[t] @ w_ih.T + h @ w_hh.T + b
        i = _sigmoid(gates[0:H])
        f = _sigmoid(gates[H : 2 * H])
        g = np.tanh(gates[2 * H : 3 * H])
        o = _sigmoid(gates[3 * H : 4 * H])
        c = f * c + i * g
        h = o * np.tanh(c)
        outs[t] = h
    return outs


def _run_lstm_vol(window_norm: np.ndarray, w: Dict[str, np.ndarray]) -> float:
    h0 = _lstm_layer_forward(
        window_norm,
        w["lstm__lstm.weight_ih_l0"],
        w["lstm__lstm.weight_hh_l0"],
        w["lstm__lstm.bias_ih_l0"],
        w["lstm__lstm.bias_hh_l0"],
    )
    h1 = _lstm_layer_forward(
        h0,
        w["lstm__lstm.weight_ih_l1"],
        w["lstm__lstm.weight_hh_l1"],
        w["lstm__lstm.bias_ih_l1"],
        w["lstm__lstm.bias_hh_l1"],
    )
    last = h1[-1]
    z = _relu(last @ w["lstm__fc1.weight"].T + w["lstm__fc1.bias"])
    out = _softplus(z @ w["lstm__fc2.weight"].T + w["lstm__fc2.bias"])
    return float(out.squeeze())


def _run_autoencoder_mse(latest_norm: np.ndarray, w: Dict[str, np.ndarray]) -> float:
    e1 = _relu(latest_norm @ w["ae__encoder.0.weight"].T + w["ae__encoder.0.bias"])
    z = _relu(e1 @ w["ae__encoder.2.weight"].T + w["ae__encoder.2.bias"])
    d1 = _relu(z @ w["ae__decoder.0.weight"].T + w["ae__decoder.0.bias"])
    recon = d1 @ w["ae__decoder.2.weight"].T + w["ae__decoder.2.bias"]
    return float(np.mean((latest_norm - recon) ** 2))


def _run_multimodal_score(
    vol_pred: float,
    ae_mse: float,
    ae_threshold: float,
    sentiment_info: Dict,
    latest_raw: np.ndarray,
    sector_idx: int,
    w: Dict[str, np.ndarray],
) -> float:
    anom_ratio = float(np.clip(ae_mse / max(ae_threshold, 1e-4), 0.0, 3.0))
    sent_score = float(sentiment_info.get("sentiment_score", 0.0))
    pos_p = float(sentiment_info.get("positive_prob", 0.33))
    neg_p = float(sentiment_info.get("negative_prob", 0.33))

    cont = np.array(
        [
            vol_pred,
            anom_ratio,
            sent_score,
            pos_p,
            neg_p,
            float(latest_raw[2]),  # vol_20d
            float(latest_raw[5]),  # drawdown_20d
            float(latest_raw[3]),  # rsi_14
        ],
        dtype=np.float32,
    )
    emb = w["mm__sector_emb.weight"][sector_idx]
    fused = np.concatenate([cont, emb], axis=0)
    h1 = _relu(fused @ w["mm__fc1.weight"].T + w["mm__fc1.bias"])
    h2 = _relu(h1 @ w["mm__fc2.weight"].T + w["mm__fc2.bias"])
    out = _sigmoid(h2 @ w["mm__fc3.weight"].T + w["mm__fc3.bias"]) * 100.0
    return float(np.clip(out.squeeze(), 0.0, 100.0))


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=4), reraise=True)
def _fetch_close_history(ticker: str):
    df = yf.download(ticker, period="6mo", progress=False, threads=False, auto_adjust=True)
    if df.empty or "Close" not in df.columns:
        return None
    close = df["Close"]
    if hasattr(close, "ndim") and close.ndim > 1:
        close = close.iloc[:, 0]
    return close


def _regime_label(score: float, is_anomaly: bool) -> str:
    if is_anomaly or score < 35:
        return "High Stress"
    if score < 55:
        return "Elevated Risk"
    if score < 72:
        return "Moderate"
    return "Stable"


def predict_ticker_ml(
    ticker: str,
    sector: Optional[str] = None,
    sentiment_info: Optional[Dict] = None,
) -> Dict:
    """Run trained LSTM + Autoencoder + MultimodalRiskNet on live 6-month market history."""
    w = _load_bundle()
    close = _fetch_close_history(ticker)
    window_raw = extract_latest_window(close) if close is not None else None
    if window_raw is None:
        return {
            "ticker": ticker,
            "available": False,
            "predicted_vol_30d": None,
            "anomaly_score": None,
            "is_anomaly": False,
            "multimodal_risk_score": None,
            "regime": "Unavailable",
        }

    feat_mean = w["feat_mean"]
    feat_std = w["feat_std"]
    ae_threshold = float(w["ae_threshold"][0])

    window_norm = (window_raw - feat_mean) / feat_std
    latest_norm = window_norm[-1]
    latest_raw = window_raw[-1]

    pred_vol = _run_lstm_vol(window_norm, w)
    ae_mse = _run_autoencoder_mse(latest_norm, w)
    is_anomaly = ae_mse > ae_threshold

    sent = sentiment_info or {"sentiment_score": 0.0, "positive_prob": 0.33, "negative_prob": 0.33}
    sec_idx = map_sector_idx(sector)
    mm_score = _run_multimodal_score(pred_vol, ae_mse, ae_threshold, sent, latest_raw, sec_idx, w)

    return {
        "ticker": ticker,
        "available": True,
        "predicted_vol_30d": round(pred_vol, 4),
        "current_vol_20d": round(float(latest_raw[2]), 4),
        "anomaly_score": round(ae_mse, 4),
        "anomaly_threshold": round(ae_threshold, 4),
        "is_anomaly": bool(is_anomaly),
        "multimodal_risk_score": round(mm_score, 1),
        "regime": _regime_label(mm_score, is_anomaly),
    }
