"""Lexical retrieval: BM25 over Vietnamese word segmentation (R1, ADR 0013).

Vietnamese writes one syllable per space-separated token; a word is often several
syllables ("người lao động", "hợp đồng"). The text is segmented into words first
(pyvi, a CRF segmenter: "lao động" -> "lao_động"), then lower-cased; punctuation is
dropped. No stop-word list and no stemming. The same segmenter runs on the chunks and
on the question.

BM25 uses the usual defaults k1 = 1.2, b = 0.75 (not tuned on the eval set) and the
non-negative idf log(1 + (N - df + 0.5) / (df + 0.5)).

pyvi is imported lazily: it is only in the `lexical` extra.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence

from app.law.chunks import Chunk

K1 = 1.2
B = 0.75
_WORD_RE = re.compile(r"\w+")


def words(segmented: str) -> list[str]:
    """Lower-cased word tokens of a segmented text (syllables of a word joined by _)."""
    return _WORD_RE.findall(segmented.lower())


def pyvi_tokenizer() -> Callable[[str], list[str]]:
    from pyvi import ViTokenizer

    def tokenize(text: str) -> list[str]:
        return words(ViTokenizer.tokenize(text))

    return tokenize


class BM25Index:
    """Okapi BM25 over pre-tokenized documents, scored exhaustively (674 chunks)."""

    def __init__(self, docs: Sequence[list[str]], *, k1: float = K1, b: float = B) -> None:
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        n = len(docs)
        self.avgdl = (sum(self.len) / n) if n else 0.0
        df: Counter[str] = Counter()
        for t in self.tf:
            df.update(t.keys())
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        terms = [w for w in dict.fromkeys(query) if w in self.idf]  # each term once
        out = []
        for tf, dl in zip(self.tf, self.len, strict=True):
            s = 0.0
            norm = self.k1 * (1 - self.b + self.b * dl / self.avgdl) if self.avgdl else self.k1
            for w in terms:
                f = tf.get(w)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + norm)
            out.append(s)
        return out


class LexicalRetriever:
    """BM25 over the searchable chunks' embed_text (the text the dense side embeds)."""

    def __init__(self, chunks: Sequence[Chunk], tokenize: Callable[[str], list[str]]) -> None:
        self.chunks = [c for c in chunks if c.searchable]
        self.tokenize = tokenize
        self.index = BM25Index([tokenize(c.embed_text) for c in self.chunks])

    def rank(self, question: str, k: int) -> list[tuple[Chunk, float]]:
        """Top k chunks by BM25, best first; ties keep the order of the Code."""
        scores = self.index.scores(self.tokenize(question))
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], self.chunks[i].ordinal))
        return [(self.chunks[i], scores[i]) for i in order[:k] if scores[i] > 0]
