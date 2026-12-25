"""BAAI/bge-reranker-v2-m3 cross-encoder on CPU via transformers
(RERANKER_PROVIDER=bge-reranker-v2-m3).

Each (query, document) pair is scored by the model's single relevance logit; higher is
more relevant. The revision is pinned (RERANKER_MODEL_REVISION): weights are read only
from that commit. torch/transformers are imported lazily (the `embeddings` extra).

quantize="int8" applies torch dynamic int8 quantization to the Linear layers of the
same weights (no other download): smaller and usually faster on CPU, scores may shift.
"""

from __future__ import annotations

from app.providers.base import RerankResult


class BgeReranker:
    def __init__(
        self,
        *,
        model: str,
        revision: str,
        batch_size: int = 8,
        max_length: int = 1024,
        quantize: str = "",
    ) -> None:
        if not revision:
            raise ValueError("RERANKER_MODEL_REVISION must pin a commit of the reranker")
        if quantize not in ("", "int8"):
            raise ValueError(f"RERANKER_QUANTIZE must be empty or int8, not {quantize!r}")
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(model, revision=revision)
        self._model = AutoModelForSequenceClassification.from_pretrained(model, revision=revision)
        self._model.eval()
        if quantize == "int8":
            self._model = torch.ao.quantization.quantize_dynamic(
                self._model, {torch.nn.Linear}, dtype=torch.qint8
            )
        self.quantize = quantize
        self.batch_size = batch_size
        self.max_length = max_length

    def rerank(self, query: str, documents: list[str]) -> list[RerankResult]:
        torch = self._torch
        scores: list[float] = []
        with torch.inference_mode():
            for i in range(0, len(documents), self.batch_size):
                pairs = [[query, d] for d in documents[i : i + self.batch_size]]
                batch = self._tokenizer(
                    pairs,
                    padding=True,
                    truncation=True,
                    max_length=self.max_length,
                    return_tensors="pt",
                )
                scores.extend(self._model(**batch).logits.view(-1).float().tolist())
        ranked = sorted(range(len(scores)), key=lambda j: (-scores[j], j))
        return [RerankResult(index=j, score=scores[j]) for j in ranked]
