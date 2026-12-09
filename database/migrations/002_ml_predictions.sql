-- ============================================================
-- Migration 002: Deep Learning (PyTorch) & FinBERT Predictions
-- Run in Supabase Dashboard -> SQL Editor
-- ============================================================

CREATE TABLE IF NOT EXISTS ml_predictions (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                uuid REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    portfolio_id           uuid REFERENCES portfolios(id) ON DELETE CASCADE NOT NULL,
    ticker                 text NOT NULL,
    model_name             text NOT NULL, -- 'lstm_vol_v1' | 'autoencoder_v1' | 'multimodal_v1'
    predicted_vol_30d      numeric,
    anomaly_score          numeric,
    sentiment_score        numeric,       -- [-1.0, 1.0]
    sentiment_label        text,          -- 'positive' | 'neutral' | 'negative'
    multimodal_risk_score  numeric,       -- [0, 100]
    model_version          text NOT NULL DEFAULT 'v1.0',
    created_at             timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ml_predictions_portfolio
    ON ml_predictions(portfolio_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_ml_predictions_user
    ON ml_predictions(user_id, created_at DESC);

ALTER TABLE ml_predictions ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'ml_predictions'
          AND policyname = 'ml_predictions_owner_all'
    ) THEN
        CREATE POLICY "ml_predictions_owner_all"
            ON ml_predictions FOR ALL
            USING (auth.uid() = user_id)
            WITH CHECK (auth.uid() = user_id);
    END IF;
END $$;
