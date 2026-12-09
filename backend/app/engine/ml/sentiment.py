"""
Financial News Sentiment Analysis using ProsusAI/finbert (Week 5).
Dual-mode:
  - INFERENCE_MODE=local: runs Hugging Face ProsusAI/finbert locally on CPU.
  - INFERENCE_MODE=cloud: uses Gemini lightweight sentiment scoring so Render stays < 512MB RAM.
News headlines are fetched via Yahoo Finance with automatic fallback to Google News RSS.
"""

import json
import logging
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List

import yfinance as yf
from google import genai

from app.config import GOOGLE_API_KEY, INFERENCE_MODE, PRIMARY_MODEL, genai_model_name

logger = logging.getLogger(__name__)

_FINBERT_MODEL_NAME = "ProsusAI/finbert"
_FINBERT_PIPELINE = None
_FINBERT_FAILED = False


def fetch_ticker_headlines(ticker: str, max_items: int = 5) -> List[str]:
    """Fetch recent financial news headlines for a ticker (yfinance -> Google News RSS fallback)."""
    headlines: List[str] = []
    # 1. Try yfinance (wrapped safely since Yahoo occasionally blocks news endpoint)
    try:
        news = yf.Ticker(ticker).news or []
        for item in news[:max_items]:
            title = item.get("title")
            if not title and isinstance(item.get("content"), dict):
                title = item["content"].get("title")
            if title and str(title).strip():
                headlines.append(str(title).strip())
    except Exception:
        pass

    if headlines:
        return headlines[:max_items]

    # 2. Reliable Google News RSS fallback (zero extra dependencies)
    try:
        q = urllib.parse.quote(f"{ticker} stock OR ETF")
        url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        for item in root.findall(".//item")[:max_items]:
            title = item.findtext("title")
            if title and title.strip():
                headlines.append(title.strip())
    except Exception as exc:
        logger.warning("Google News RSS failed for %s: %s", ticker, exc)

    return headlines[:max_items]


def _get_finbert():
    global _FINBERT_PIPELINE, _FINBERT_FAILED
    if _FINBERT_PIPELINE is not None:
        return _FINBERT_PIPELINE
    if _FINBERT_FAILED:
        return None
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(_FINBERT_MODEL_NAME)
        model = AutoModelForSequenceClassification.from_pretrained(_FINBERT_MODEL_NAME)
        model.eval()
        _FINBERT_PIPELINE = (tokenizer, model, torch)
        return _FINBERT_PIPELINE
    except Exception as exc:
        logger.warning("FinBERT local load failed (%s); falling back to cloud scoring", exc)
        _FINBERT_FAILED = True
        return None


def _score_with_finbert(headlines: List[str]) -> Dict:
    bundle = _get_finbert()
    if bundle is None:
        return _score_with_gemini(headlines)

    tokenizer, model, torch = bundle
    inputs = tokenizer(headlines, padding=True, truncation=True, max_length=128, return_tensors="pt")
    with torch.no_grad():
        logits = model(**inputs).logits
        probs = torch.softmax(logits, dim=-1).cpu().numpy()

    # ProsusAI/finbert id2label: {0: 'positive', 1: 'negative', 2: 'neutral'}
    id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
    pos_idx = next((i for i, l in id2label.items() if "pos" in l), 0)
    neg_idx = next((i for i, l in id2label.items() if "neg" in l), 1)
    neu_idx = next((i for i, l in id2label.items() if "neu" in l), 2)

    mean_pos = float(probs[:, pos_idx].mean())
    mean_neg = float(probs[:, neg_idx].mean())
    mean_neu = float(probs[:, neu_idx].mean())
    score = mean_pos - mean_neg
    label = "positive" if score > 0.12 else ("negative" if score < -0.12 else "neutral")

    return {
        "sentiment_score": round(score, 3),
        "sentiment_label": label,
        "positive_prob": round(mean_pos, 3),
        "negative_prob": round(mean_neg, 3),
        "neutral_prob": round(mean_neu, 3),
        "model_used": "ProsusAI/finbert",
    }


def _score_with_gemini(headlines: List[str]) -> Dict:
    if not GOOGLE_API_KEY or not headlines:
        return {
            "sentiment_score": 0.0,
            "sentiment_label": "neutral",
            "positive_prob": 0.33,
            "negative_prob": 0.33,
            "neutral_prob": 0.34,
            "model_used": "fallback_neutral",
        }
    prompt = (
        "Act as FinBERT financial sentiment classifier. Score the overall financial sentiment of these headlines.\n"
        f"Headlines:\n" + "\n".join(f"- {h}" for h in headlines) + "\n\n"
        'Return ONLY valid JSON: {"positive": 0.0-1.0, "negative": 0.0-1.0, "neutral": 0.0-1.0} summing to 1.0.'
    )
    try:
        client = genai.Client(api_key=GOOGLE_API_KEY)
        resp = client.models.generate_content(
            model=genai_model_name(PRIMARY_MODEL),
            contents=prompt,
            config={"temperature": 0.0},
        )
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()
        parsed = json.loads(raw)
        pos = float(parsed.get("positive", 0.33))
        neg = float(parsed.get("negative", 0.33))
        neu = float(parsed.get("neutral", 0.34))
        score = pos - neg
        label = "positive" if score > 0.12 else ("negative" if score < -0.12 else "neutral")
        return {
            "sentiment_score": round(score, 3),
            "sentiment_label": label,
            "positive_prob": round(pos, 3),
            "negative_prob": round(neg, 3),
            "neutral_prob": round(neu, 3),
            "model_used": "gemini-cloud-finbert-fallback",
        }
    except Exception as exc:
        logger.warning("Gemini sentiment fallback failed: %s", exc)
        return {
            "sentiment_score": 0.0,
            "sentiment_label": "neutral",
            "positive_prob": 0.33,
            "negative_prob": 0.33,
            "neutral_prob": 0.34,
            "model_used": "fallback_neutral",
        }


def analyze_ticker_sentiment(ticker: str, max_items: int = 5) -> Dict:
    """Fetch recent news for a ticker and score sentiment with FinBERT (local) or Gemini (cloud)."""
    headlines = fetch_ticker_headlines(ticker, max_items=max_items)
    if not headlines:
        return {
            "ticker": ticker,
            "sentiment_score": 0.0,
            "sentiment_label": "neutral",
            "positive_prob": 0.33,
            "negative_prob": 0.33,
            "neutral_prob": 0.34,
            "headlines_count": 0,
            "top_headline": None,
            "model_used": "no_news",
        }

    scored = _score_with_finbert(headlines) if INFERENCE_MODE == "local" else _score_with_gemini(headlines)
    return {
        "ticker": ticker,
        **scored,
        "headlines_count": len(headlines),
        "top_headline": headlines[0],
    }
