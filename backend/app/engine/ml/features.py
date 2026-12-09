"""Pure NumPy/Pandas feature engineering for PyTorch time-series, anomaly, and multimodal models."""

from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

SEQ_LEN = 30
FEATURE_NAMES = [
    "log_return",
    "vol_5d",
    "vol_20d",
    "rsi_14",
    "ma_ratio_20",
    "drawdown_20d",
]
N_FEATURES = len(FEATURE_NAMES)

SECTORS = [
    "Unknown",
    "Technology",
    "Financial Services",
    "Healthcare",
    "Consumer Cyclical",
    "Communication Services",
    "Industrials",
    "Consumer Defensive",
    "Energy",
    "Utilities",
    "Real Estate",
    "Basic Materials",
    "ETF / Index",
    "Fixed Income",
]
SECTOR_TO_IDX: Dict[str, int] = {s: i for i, s in enumerate(SECTORS)}


def map_sector_idx(sector: Optional[str]) -> int:
    if not sector:
        return 0
    s = sector.strip()
    if s in SECTOR_TO_IDX:
        return SECTOR_TO_IDX[s]
    low = s.lower()
    if "tech" in low:
        return SECTOR_TO_IDX["Technology"]
    if "finan" in low or "bank" in low:
        return SECTOR_TO_IDX["Financial Services"]
    if "health" in low or "pharma" in low:
        return SECTOR_TO_IDX["Healthcare"]
    if "bond" in low or "fixed" in low or "treasury" in low:
        return SECTOR_TO_IDX["Fixed Income"]
    if "etf" in low or "index" in low or "fund" in low:
        return SECTOR_TO_IDX["ETF / Index"]
    return 0


def compute_ohlcv_features(close_series: pd.Series) -> pd.DataFrame:
    """Compute 6 normalized technical/risk features from a daily Close price series."""
    close = pd.Series(close_series).dropna().astype(float)
    if len(close) < 25:
        return pd.DataFrame(columns=FEATURE_NAMES)

    log_ret = np.log(close / close.shift(1))
    vol_5d = log_ret.rolling(5).std() * np.sqrt(252.0)
    vol_20d = log_ret.rolling(20).std() * np.sqrt(252.0)

    # 14-day RSI scaled to [-1, 1]
    delta = close.diff()
    gain = delta.clip(lower=0.0).rolling(14).mean()
    loss = (-delta.clip(upper=0.0)).rolling(14).mean().replace(0.0, 1e-9)
    rs = gain / loss
    rsi_14 = (100.0 - (100.0 / (1.0 + rs))) / 50.0 - 1.0

    ma_20 = close.rolling(20).mean().replace(0.0, np.nan)
    ma_ratio_20 = (close / ma_20) - 1.0

    roll_max_20 = close.rolling(20).max().replace(0.0, np.nan)
    drawdown_20d = (close / roll_max_20) - 1.0

    df = pd.DataFrame(
        {
            "log_return": log_ret,
            "vol_5d": vol_5d,
            "vol_20d": vol_20d,
            "rsi_14": rsi_14,
            "ma_ratio_20": ma_ratio_20,
            "drawdown_20d": drawdown_20d,
        },
        index=close.index,
    ).dropna()

    # Clip extreme outliers for numerical stability
    df["log_return"] = df["log_return"].clip(-0.25, 0.25)
    df["vol_5d"] = df["vol_5d"].clip(0.0, 2.0)
    df["vol_20d"] = df["vol_20d"].clip(0.0, 2.0)
    df["ma_ratio_20"] = df["ma_ratio_20"].clip(-0.5, 0.5)
    df["drawdown_20d"] = df["drawdown_20d"].clip(-0.6, 0.0)
    return df


def build_supervised_windows(
    feat_df: pd.DataFrame,
    seq_len: int = SEQ_LEN,
    horizon: int = 30,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Build (X_seq, y_vol_30d, persistence_vol) arrays from a feature DataFrame.
    Target y_vol_30d = realized annualized volatility over the NEXT `horizon` trading days.
    """
    values = feat_df[FEATURE_NAMES].to_numpy(dtype=np.float32)
    log_rets = feat_df["log_return"].to_numpy(dtype=np.float32)
    vol_20d = feat_df["vol_20d"].to_numpy(dtype=np.float32)

    n = len(values)
    X_list: List[np.ndarray] = []
    y_list: List[float] = []
    pers_list: List[float] = []

    for i in range(seq_len, n - horizon):
        window = values[i - seq_len : i]
        future_rets = log_rets[i : i + horizon]
        future_vol = float(np.std(future_rets) * np.sqrt(252.0))
        if np.isfinite(future_vol):
            X_list.append(window)
            y_list.append(min(future_vol, 1.5))
            pers_list.append(float(vol_20d[i - 1]))

    if not X_list:
        return (
            np.zeros((0, seq_len, N_FEATURES), dtype=np.float32),
            np.zeros((0,), dtype=np.float32),
            np.zeros((0,), dtype=np.float32),
        )
    return (
        np.stack(X_list, axis=0),
        np.array(y_list, dtype=np.float32),
        np.array(pers_list, dtype=np.float32),
    )


def extract_latest_window(close_series: pd.Series, seq_len: int = SEQ_LEN) -> Optional[np.ndarray]:
    """Return the latest (seq_len, N_FEATURES) float32 window for live inference."""
    feat_df = compute_ohlcv_features(close_series)
    if len(feat_df) < seq_len:
        return None
    return feat_df[FEATURE_NAMES].iloc[-seq_len:].to_numpy(dtype=np.float32)
