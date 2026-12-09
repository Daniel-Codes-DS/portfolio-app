# Hybrid RAG Evaluation Report

- Queries: 30 (English + Hebrew)
- Reranker: `cross_encoder`

## Retrieval Comparison (@5)

| Mode | Recall@5 | MRR@5 | NDCG@5 |
| :--- | ---: | ---: | ---: |
| dense | 1.0000 | 0.9122 | 0.9339 |
| lexical | 0.0000 | 0.0000 | 0.0000 |
| hybrid | 1.0000 | 0.9122 | 0.9339 |
| hybrid+rerank | 0.9667 | 0.8428 | 0.8737 |

## Generation & Groundedness

- Evaluated queries: 10
- Mean Groundedness: **0.9000**
- Mean Answer Keyword Hit Rate: **0.9000**
