"""Two ways to turn text into vectors. Both return L2-normalised float32 rows,
so an inner product between two rows is their cosine similarity."""
import os

import numpy as np


class TfidfEmbedder:
    """Words plus character n-grams. Fast, offline, and only as good as the wording."""

    name = "tfidf"

    def __init__(self):
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.pipeline import FeatureUnion

        self._model = FeatureUnion([
            ("words", TfidfVectorizer(sublinear_tf=True)),
            ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        ])

    def fit(self, texts: list[str]) -> "TfidfEmbedder":
        self._model.fit(texts)
        return self

    def encode(self, texts: list[str]) -> np.ndarray:
        return _normalise(self._model.transform(texts).toarray())


class MiniLMEmbedder:
    """Sentence embeddings. Understands that a 'booking' is a 'reservation'.

    Downloads about 90 MB on first use. On a machine without internet access, set
    MINILM_DIR to a folder that already holds the ONNX model and tokenizer.
    """

    name = "minilm"

    def __init__(self):
        try:
            from fastembed import TextEmbedding
        except ImportError as error:
            raise RuntimeError('MiniLM needs an extra install: pip install -e ".[minilm]"') from error
        self._model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2",
                                    specific_model_path=os.getenv("MINILM_DIR"))

    def fit(self, texts: list[str]) -> "MiniLMEmbedder":
        return self  # already trained

    def encode(self, texts: list[str]) -> np.ndarray:
        return _normalise(list(self._model.embed(texts)))


def _normalise(vectors) -> np.ndarray:
    vectors = np.asarray(vectors, dtype="float32")
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.ascontiguousarray(vectors / np.maximum(lengths, 1e-12))


EMBEDDERS = {"tfidf": TfidfEmbedder, "minilm": MiniLMEmbedder}


def make_embedder(name: str):
    return EMBEDDERS[name]()
