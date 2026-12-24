"""BGE-M3 dense embeddings on CPU via transformers (EMBEDDING_PROVIDER=bge-m3).

Dense BGE-M3 vectors are the normalised [CLS] hidden state of the last layer.
torch/transformers are imported lazily: they are only in the `embeddings` extra.

The pinned revision of BAAI/bge-m3 ships only pytorch_model.bin. transformers would
then fetch model.safetensors from a Hub conversion PR (refs/pr/...) in a background
thread, i.e. files outside the pinned revision. That is switched off: weights are read
only from the pinned commit.
"""

from __future__ import annotations

from app.providers.base import EmbeddingIdentity


class BgeM3Embedding:
    def __init__(
        self, *, model: str, revision: str, dim: int, batch_size: int = 8, max_length: int = 8192
    ) -> None:
        import os

        os.environ["DISABLE_SAFETENSORS_CONVERSION"] = "true"
        import torch
        from transformers import AutoModel, AutoTokenizer

        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(model, revision=revision)
        self._model = AutoModel.from_pretrained(model, revision=revision, use_safetensors=False)
        self._model.eval()
        hidden = self._model.config.hidden_size
        if hidden != dim:
            raise ValueError(f"EMBEDDING_DIM={dim} but {model} produces {hidden}-d vectors")
        self.dim = dim
        self.identity = EmbeddingIdentity("bge-m3", model, revision)
        self.batch_size = batch_size
        self.max_length = max_length

    def embed(self, texts: list[str]) -> list[list[float]]:
        torch = self._torch
        out: list[list[float]] = []
        with torch.inference_mode():
            for i in range(0, len(texts), self.batch_size):
                batch = self._tokenizer(
                    texts[i : i + self.batch_size],
                    padding=True,
                    truncation=True,
                    max_length=self.max_length,
                    return_tensors="pt",
                )
                cls = self._model(**batch).last_hidden_state[:, 0]
                cls = torch.nn.functional.normalize(cls, p=2, dim=-1)
                out.extend(cls.tolist())
        return out
