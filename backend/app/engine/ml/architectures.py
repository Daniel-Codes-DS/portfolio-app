"""PyTorch neural network architectures for Weeks 1-3 & 6 of the course syllabus."""

import torch
import torch.nn as nn

from app.engine.ml.features import N_FEATURES, SECTORS, SEQ_LEN


class VolatilityMLP(nn.Module):
    """Week 2 baseline: Multi-Layer Perceptron with BatchNorm and Dropout on flattened windows."""

    def __init__(self, seq_len: int = SEQ_LEN, n_features: int = N_FEATURES, hidden_dim: int = 64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),
            nn.Linear(seq_len * n_features, hidden_dim),
            nn.BatchNorm1d(hidden_dim),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, 32),
            nn.BatchNorm1d(32),
            nn.ReLU(),
            nn.Linear(32, 1),
            nn.Softplus(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class VolatilityCNN1D(nn.Module):
    """Week 2 architecture: 1D Convolutional Network over temporal market windows."""

    def __init__(self, n_features: int = N_FEATURES):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv1d(n_features, 32, kernel_size=5, padding=2),
            nn.BatchNorm1d(32),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Conv1d(32, 32, kernel_size=3, padding=1),
            nn.BatchNorm1d(32),
            nn.ReLU(),
        )
        self.head = nn.Sequential(
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
            nn.Softplus(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, seq_len, n_features) -> (batch, n_features, seq_len)
        h = self.conv(x.transpose(1, 2))
        pooled = h.mean(dim=-1)
        return self.head(pooled).squeeze(-1)


class VolatilityLSTM(nn.Module):
    """Week 3 architecture: 2-layer LSTM predicting 30-day forward annualized volatility."""

    def __init__(self, n_features: int = N_FEATURES, hidden_dim: int = 32, num_layers: int = 2):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=n_features,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=0.15 if num_layers > 1 else 0.0,
        )
        self.fc1 = nn.Linear(hidden_dim, 16)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(16, 1)
        self.softplus = nn.Softplus()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        last_hidden = out[:, -1, :]
        h = self.relu(self.fc1(last_hidden))
        return self.softplus(self.fc2(h)).squeeze(-1)


class MarketAutoencoder(nn.Module):
    """Week 3 architecture: Unsupervised Autoencoder for market-regime anomaly detection."""

    def __init__(self, input_dim: int = N_FEATURES, bottleneck_dim: int = 3):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, 16),
            nn.ReLU(),
            nn.Linear(16, bottleneck_dim),
            nn.ReLU(),
        )
        self.decoder = nn.Sequential(
            nn.Linear(bottleneck_dim, 16),
            nn.ReLU(),
            nn.Linear(16, input_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        z = self.encoder(x)
        return self.decoder(z)


class MultimodalRiskNet(nn.Module):
    """
    Week 6 architecture: Multimodal fusion network combining:
      - Temporal volatility & anomaly signals from LSTM + Autoencoder (2 dims)
      - NLP sentiment features from FinBERT: [sentiment_score, pos_prob, neg_prob] (3 dims)
      - Tabular risk/momentum features: [vol_20d, drawdown_20d, rsi_14] (3 dims)
      - Categorical Sector nn.Embedding (4 dims)
    Outputs a bounded 0-100 stability/health score (higher = stronger / lower risk stress).
    """

    def __init__(self, num_sectors: int = len(SECTORS), sector_emb_dim: int = 4):
        super().__init__()
        self.sector_emb = nn.Embedding(num_sectors, sector_emb_dim)
        # 2 (temporal) + 3 (sentiment) + 3 (tabular) + 4 (sector_emb) = 12
        self.fc1 = nn.Linear(8 + sector_emb_dim, 24)
        self.relu1 = nn.ReLU()
        self.fc2 = nn.Linear(24, 12)
        self.relu2 = nn.ReLU()
        self.fc3 = nn.Linear(12, 1)

    def forward(self, continuous_x: torch.Tensor, sector_idx: torch.Tensor) -> torch.Tensor:
        emb = self.sector_emb(sector_idx)
        fused = torch.cat([continuous_x, emb], dim=-1)
        h = self.relu1(self.fc1(fused))
        h = self.relu2(self.fc2(h))
        return torch.sigmoid(self.fc3(h)).squeeze(-1) * 100.0
