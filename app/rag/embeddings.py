"""Text embeddings. The model is loaded on first use, not at import."""

from functools import lru_cache

MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def create_embeddings(chunks):
    return _model().encode(chunks, convert_to_numpy=True)
