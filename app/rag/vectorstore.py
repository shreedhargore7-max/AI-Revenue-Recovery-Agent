"""ChromaDB store for the uploaded PDF."""

from functools import lru_cache

import chromadb

from app.config import PROJECT_ROOT

CHROMA_PATH = PROJECT_ROOT / "chroma_db"
COLLECTION_NAME = "pdf_documents"


@lru_cache(maxsize=1)
def _client():
    return chromadb.PersistentClient(path=str(CHROMA_PATH))


def _collection():
    return _client().get_or_create_collection(name=COLLECTION_NAME)


def replace_document(chunks, embeddings):
    """Store a document, replacing the one stored before."""
    _collection()
    _client().delete_collection(name=COLLECTION_NAME)
    _collection().add(
        ids=[f"chunk_{i}" for i in range(len(chunks))],
        documents=chunks,
        embeddings=embeddings.tolist(),
    )


def search(query_embedding, top_k=3):
    return _collection().query(
        query_embeddings=[query_embedding.tolist()],
        n_results=top_k,
    )


def get_document_count():
    return _collection().count()
