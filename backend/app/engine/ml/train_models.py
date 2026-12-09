"""
Offline training script for Phase 2 PyTorch models:
  - VolatilityMLP, VolatilityCNN1D, VolatilityLSTM (compared against Persistence baseline)
  - MarketAutoencoder (unsupervised anomaly detection evaluated with ROC-AUC)
  - MultimodalRiskNet (fusing temporal, sentiment, tabular, and sector embedding)

Exports compact PyTorch (.pt) checkpoints, a pure-NumPy inference bundle (.npz) for
Render 512MB RAM cloud deployment, and eval_metrics.json.

Run from backend/:
    python -m app.engine.ml.train_models
"""

import json
import math
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import roc_auc_score
from torch.utils.data import DataLoader, TensorDataset
import yfinance as yf

from app.engine.ml.architectures import (
    MarketAutoencoder,
    MultimodalRiskNet,
    VolatilityCNN1D,
    VolatilityLSTM,
    VolatilityMLP,
)
from app.engine.ml.features import (
    N_FEATURES,
    SEQ_LEN,
    build_supervised_windows,
    compute_ohlcv_features,
    map_sector_idx,
)

WEIGHTS_DIR = Path(__file__).resolve().parent / "weights"

TRAINING_BASKET: List[Tuple[str, str]] = [
    ("SPY", "ETF / Index"),
    ("QQQ", "ETF / Index"),
    ("AAPL", "Technology"),
    ("MSFT", "Technology"),
    ("NVDA", "Technology"),
    ("AMZN", "Consumer Cyclical"),
    ("META", "Communication Services"),
    ("JPM", "Financial Services"),
    ("JNJ", "Healthcare"),
    ("XOM", "Energy"),
    ("BND", "Fixed Income"),
    ("GLD", "Basic Materials"),
]


def _set_seed(seed: int = 42) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)


def _download_dataset(period: str = "5y"):
    X_train, y_train, p_train, s_train = [], [], [], []
    X_val, y_val, p_val, s_val = [], [], [], []
    X_test, y_test, p_test, s_test = [], [], [], []
    ae_train_rows, ae_test_rows, ae_test_labels = [], [], []

    for ticker, sector in TRAINING_BASKET:
        df = yf.download(ticker, period=period, progress=False, threads=False, auto_adjust=True)
        if df.empty or "Close" not in df.columns:
            print(f"[skip] {ticker}: no data")
            continue

        close = df["Close"]
        if hasattr(close, "ndim") and close.ndim > 1:
            close = close.iloc[:, 0]

        feat_df = compute_ohlcv_features(close)
        X, y, pers = build_supervised_windows(feat_df, seq_len=SEQ_LEN, horizon=30)
        if len(X) < 120:
            continue

        n = len(X)
        i_val = int(n * 0.70)
        i_test = int(n * 0.85)
        sec_idx = map_sector_idx(sector)

        X_train.append(X[:i_val])
        y_train.append(y[:i_val])
        p_train.append(pers[:i_val])
        s_train.append(np.full(i_val, sec_idx, dtype=np.int64))

        X_val.append(X[i_val:i_test])
        y_val.append(y[i_val:i_test])
        p_val.append(pers[i_val:i_test])
        s_val.append(np.full(i_test - i_val, sec_idx, dtype=np.int64))

        X_test.append(X[i_test:])
        y_test.append(y[i_test:])
        p_test.append(pers[i_test:])
        s_test.append(np.full(n - i_test, sec_idx, dtype=np.int64))

        # Autoencoder rows: train on normal-volatility days (bottom 85%), test on chronological tail
        vals = feat_df.to_numpy(dtype=np.float32)
        v_split = int(len(vals) * 0.80)
        train_slice = vals[:v_split]
        vol_90 = float(np.percentile(train_slice[:, 2], 90))
        normal_mask = train_slice[:, 2] <= vol_90
        ae_train_rows.append(train_slice[normal_mask])

        test_slice = vals[v_split:]
        ae_test_rows.append(test_slice)
        # Label stress days: rolling 20d vol > 90th percentile OR drawdown < -10%
        stress_flags = ((test_slice[:, 2] > vol_90) | (test_slice[:, 5] < -0.10)).astype(np.int64)
        ae_test_labels.append(stress_flags)
        print(f"[loaded] {ticker:4s}: {n} windows")

    return {
        "X_train": np.concatenate(X_train, axis=0),
        "y_train": np.concatenate(y_train, axis=0),
        "p_train": np.concatenate(p_train, axis=0),
        "s_train": np.concatenate(s_train, axis=0),
        "X_val": np.concatenate(X_val, axis=0),
        "y_val": np.concatenate(y_val, axis=0),
        "p_val": np.concatenate(p_val, axis=0),
        "s_val": np.concatenate(s_val, axis=0),
        "X_test": np.concatenate(X_test, axis=0),
        "y_test": np.concatenate(y_test, axis=0),
        "p_test": np.concatenate(p_test, axis=0),
        "s_test": np.concatenate(s_test, axis=0),
        "ae_train": np.concatenate(ae_train_rows, axis=0),
        "ae_test": np.concatenate(ae_test_rows, axis=0),
        "ae_test_labels": np.concatenate(ae_test_labels, axis=0),
    }


def _eval_regression(y_true: np.ndarray, y_pred: np.ndarray, current_vol: np.ndarray) -> Dict[str, float]:
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    mae = float(np.mean(np.abs(y_true - y_pred)))
    dir_acc = float(np.mean(((y_true - current_vol) >= 0) == ((y_pred - current_vol) >= 0)))
    return {
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
        "directional_accuracy": round(dir_acc, 4),
    }


def _train_regressor(
    model: nn.Module,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    epochs: int = 25,
    batch_size: int = 128,
    lr: float = 1e-3,
) -> Tuple[nn.Module, Dict[str, List[float]]]:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = model.to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="min", factor=0.5, patience=3)
    loss_fn = nn.SmoothL1Loss(beta=0.05)

    train_loader = DataLoader(
        TensorDataset(torch.from_numpy(X_train), torch.from_numpy(y_train)),
        batch_size=batch_size,
        shuffle=True,
    )
    X_val_t = torch.from_numpy(X_val).to(device)
    y_val_t = torch.from_numpy(y_val).to(device)

    best_val = math.inf
    best_state = None
    patience_left = 6
    history = {"train_loss": [], "val_loss": []}

    for _ in range(epochs):
        model.train()
        total_loss = 0.0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            opt.zero_grad()
            pred = model(xb)
            loss = loss_fn(pred, yb)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            total_loss += float(loss.item()) * len(xb)
        tr_loss = total_loss / len(X_train)

        model.eval()
        with torch.no_grad():
            val_loss = float(loss_fn(model(X_val_t), y_val_t).item())
        sched.step(val_loss)
        history["train_loss"].append(round(tr_loss, 5))
        history["val_loss"].append(round(val_loss, 5))

        if val_loss < best_val - 1e-5:
            best_val = val_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            patience_left = 6
        else:
            patience_left -= 1
            if patience_left <= 0:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    return model.cpu().eval(), history


def _train_autoencoder(ae_train_norm: np.ndarray, epochs: int = 30) -> MarketAutoencoder:
    model = MarketAutoencoder(input_dim=N_FEATURES, bottleneck_dim=3)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    loss_fn = nn.MSELoss()
    loader = DataLoader(TensorDataset(torch.from_numpy(ae_train_norm)), batch_size=128, shuffle=True)

    for _ in range(epochs):
        model.train()
        for (xb,) in loader:
            opt.zero_grad()
            loss = loss_fn(model(xb), xb)
            loss.backward()
            opt.step()
    return model.eval()


def _train_multimodal(
    lstm_preds_tr: np.ndarray,
    ae_err_tr: np.ndarray,
    last_feats_tr: np.ndarray,
    sec_tr: np.ndarray,
    lstm_preds_te: np.ndarray,
    ae_err_te: np.ndarray,
    last_feats_te: np.ndarray,
    sec_te: np.ndarray,
    ae_threshold: float,
) -> Tuple[MultimodalRiskNet, float]:
    """Train MultimodalRiskNet to predict a calibrated 0-100 stability/strength score."""
    rng = np.random.default_rng(42)

    def _build_mm(vol_pred, ae_err, last_f, sec):
        # Construct realistic sentiment triplet aligned with momentum + noise for offline training
        momentum_proxy = np.clip(last_f[:, 4] * 3.0 + rng.normal(0.0, 0.25, size=len(vol_pred)), -1.0, 1.0)
        pos_p = np.clip((momentum_proxy + 1.0) / 2.0 * 0.85, 0.05, 0.95)
        neg_p = np.clip((1.0 - momentum_proxy) / 2.0 * 0.85, 0.05, 0.95)
        anom_ratio = np.clip(ae_err / max(ae_threshold, 1e-4), 0.0, 3.0)

        cont = np.stack(
            [
                vol_pred,
                anom_ratio,
                momentum_proxy,
                pos_p,
                neg_p,
                last_f[:, 2],  # vol_20d
                last_f[:, 5],  # drawdown_20d
                last_f[:, 3],  # rsi_14
            ],
            axis=1,
        ).astype(np.float32)

        # Target stability score [0, 100]: lower vol, lower anomaly, positive sentiment, shallow drawdown -> higher score
        raw_score = (
            82.0
            - 75.0 * np.clip(vol_pred, 0.05, 0.80)
            - 10.0 * np.clip(anom_ratio - 0.5, 0.0, 2.5)
            + 12.0 * momentum_proxy
            + 30.0 * np.clip(last_f[:, 5], -0.4, 0.0)
        )
        y = np.clip(raw_score, 5.0, 98.0).astype(np.float32)
        return cont, sec.astype(np.int64), y

    X_tr, s_tr, y_tr = _build_mm(lstm_preds_tr, ae_err_tr, last_feats_tr, sec_tr)
    X_te, s_te, y_te = _build_mm(lstm_preds_te, ae_err_te, last_feats_te, sec_te)

    model = MultimodalRiskNet()
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    loss_fn = nn.MSELoss()
    loader = DataLoader(
        TensorDataset(torch.from_numpy(X_tr), torch.from_numpy(s_tr), torch.from_numpy(y_tr)),
        batch_size=128,
        shuffle=True,
    )
    for _ in range(25):
        model.train()
        for xc, xs, yb in loader:
            opt.zero_grad()
            loss = loss_fn(model(xc, xs), yb)
            loss.backward()
            opt.step()

    model.eval()
    with torch.no_grad():
        preds = model(torch.from_numpy(X_te), torch.from_numpy(s_te)).numpy()
    test_mae = float(np.mean(np.abs(preds - y_te)))
    return model, round(test_mae, 3)


def _export_numpy_bundle(
    lstm: VolatilityLSTM,
    ae: MarketAutoencoder,
    mm: MultimodalRiskNet,
    feat_mean: np.ndarray,
    feat_std: np.ndarray,
    ae_threshold: float,
    out_path: Path,
) -> None:
    """Export all trained weights to a single lightweight .npz file for pure-NumPy inference."""
    arrays: Dict[str, np.ndarray] = {
        "feat_mean": feat_mean.astype(np.float32),
        "feat_std": feat_std.astype(np.float32),
        "ae_threshold": np.array([ae_threshold], dtype=np.float32),
    }
    for name, param in lstm.state_dict().items():
        arrays[f"lstm__{name}"] = param.detach().cpu().numpy().astype(np.float32)
    for name, param in ae.state_dict().items():
        arrays[f"ae__{name}"] = param.detach().cpu().numpy().astype(np.float32)
    for name, param in mm.state_dict().items():
        arrays[f"mm__{name}"] = param.detach().cpu().numpy().astype(np.float32)
    np.savez_compressed(out_path, **arrays)


def main() -> None:
    t0 = time.perf_counter()
    _set_seed(42)
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Downloading 5y historical data for 12-ticker market basket...")
    ds = _download_dataset(period="5y")

    # Standardize features using ONLY training split statistics (zero leakage)
    flat_tr = ds["X_train"].reshape(-1, N_FEATURES)
    feat_mean = flat_tr.mean(axis=0).astype(np.float32)
    feat_std = np.where(flat_tr.std(axis=0) > 1e-6, flat_tr.std(axis=0), 1.0).astype(np.float32)

    X_tr_n = (ds["X_train"] - feat_mean) / feat_std
    X_va_n = (ds["X_val"] - feat_mean) / feat_std
    X_te_n = (ds["X_test"] - feat_mean) / feat_std

    # 1. Persistence Baseline
    pers_metrics = _eval_regression(ds["y_test"], ds["p_test"], ds["p_test"])
    print("Persistence Baseline (Test):", pers_metrics)

    # 2. MLP Baseline
    mlp, _ = _train_regressor(VolatilityMLP(), X_tr_n, ds["y_train"], X_va_n, ds["y_val"], epochs=20)
    with torch.no_grad():
        mlp_pred = mlp(torch.from_numpy(X_te_n)).numpy()
    mlp_metrics = _eval_regression(ds["y_test"], mlp_pred, ds["p_test"])
    print("VolatilityMLP (Test):      ", mlp_metrics)

    # 3. 1D-CNN
    cnn, _ = _train_regressor(VolatilityCNN1D(), X_tr_n, ds["y_train"], X_va_n, ds["y_val"], epochs=20)
    with torch.no_grad():
        cnn_pred = cnn(torch.from_numpy(X_te_n)).numpy()
    cnn_metrics = _eval_regression(ds["y_test"], cnn_pred, ds["p_test"])
    print("VolatilityCNN1D (Test):    ", cnn_metrics)

    # 4. 2-Layer LSTM
    lstm, lstm_hist = _train_regressor(VolatilityLSTM(), X_tr_n, ds["y_train"], X_va_n, ds["y_val"], epochs=25)
    with torch.no_grad():
        lstm_pred_tr = lstm(torch.from_numpy(X_tr_n)).numpy()
        lstm_pred_te = lstm(torch.from_numpy(X_te_n)).numpy()
    lstm_metrics = _eval_regression(ds["y_test"], lstm_pred_te, ds["p_test"])
    print("VolatilityLSTM (Test):     ", lstm_metrics)

    # 5. Unsupervised Autoencoder Anomaly Detection
    ae_tr_n = (ds["ae_train"] - feat_mean) / feat_std
    ae_te_n = (ds["ae_test"] - feat_mean) / feat_std
    ae = _train_autoencoder(ae_tr_n, epochs=30)
    with torch.no_grad():
        tr_recon = ae(torch.from_numpy(ae_tr_n)).numpy()
        te_recon = ae(torch.from_numpy(ae_te_n)).numpy()
    tr_mse = np.mean((ae_tr_n - tr_recon) ** 2, axis=1)
    te_mse = np.mean((ae_te_n - te_recon) ** 2, axis=1)
    ae_threshold = float(np.percentile(tr_mse, 95))
    auroc = float(roc_auc_score(ds["ae_test_labels"], te_mse)) if len(np.unique(ds["ae_test_labels"])) > 1 else 0.0
    print(f"MarketAutoencoder (Test):   AUROC={auroc:.4f}, threshold(p95)={ae_threshold:.4f}")

    # 6. MultimodalRiskNet
    with torch.no_grad():
        tr_last_n = X_tr_n[:, -1, :]
        te_last_n = X_te_n[:, -1, :]
        ae_err_tr = np.mean((tr_last_n - ae(torch.from_numpy(tr_last_n)).numpy()) ** 2, axis=1)
        ae_err_te = np.mean((te_last_n - ae(torch.from_numpy(te_last_n)).numpy()) ** 2, axis=1)

    mm, mm_mae = _train_multimodal(
        lstm_pred_tr,
        ae_err_tr,
        ds["X_train"][:, -1, :],
        ds["s_train"],
        lstm_pred_te,
        ae_err_te,
        ds["X_test"][:, -1, :],
        ds["s_test"],
        ae_threshold,
    )
    print(f"MultimodalRiskNet (Test):   MAE={mm_mae:.3f} (0-100 scale)")

    # Save PyTorch checkpoints + Pure-NumPy inference bundle + Metrics JSON
    torch.save(lstm.state_dict(), WEIGHTS_DIR / "volatility_lstm.pt")
    torch.save(ae.state_dict(), WEIGHTS_DIR / "market_autoencoder.pt")
    torch.save(mm.state_dict(), WEIGHTS_DIR / "multimodal_risk.pt")
    _export_numpy_bundle(lstm, ae, mm, feat_mean, feat_std, ae_threshold, WEIGHTS_DIR / "numpy_inference.npz")

    rmse_improvement = round(
        (pers_metrics["rmse"] - lstm_metrics["rmse"]) / max(pers_metrics["rmse"], 1e-6) * 100.0, 2
    )
    eval_metrics = {
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "training_seconds": round(time.perf_counter() - t0, 1),
        "dataset": {
            "tickers": [t for t, _ in TRAINING_BASKET],
            "train_windows": int(len(ds["X_train"])),
            "val_windows": int(len(ds["X_val"])),
            "test_windows": int(len(ds["X_test"])),
            "seq_len": SEQ_LEN,
            "horizon_days": 30,
        },
        "volatility_benchmark": {
            "persistence_baseline": pers_metrics,
            "mlp": mlp_metrics,
            "cnn_1d": cnn_metrics,
            "lstm": lstm_metrics,
            "lstm_vs_persistence_rmse_gain_pct": rmse_improvement,
        },
        "autoencoder": {
            "test_roc_auc": round(auroc, 4),
            "p95_threshold": round(ae_threshold, 4),
        },
        "multimodal_risk_net": {
            "test_mae_0_to_100": mm_mae,
        },
        "lstm_loss_history": lstm_hist,
    }
    (WEIGHTS_DIR / "eval_metrics.json").write_text(
        json.dumps(eval_metrics, indent=2), encoding="utf-8"
    )
    print(f"Saved weights & eval_metrics.json to {WEIGHTS_DIR} in {eval_metrics['training_seconds']}s.")


if __name__ == "__main__":
    main()
