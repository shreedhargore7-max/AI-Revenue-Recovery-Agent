"""PDF question answering: index a PDF, then find the relevant parts."""

from app.rag.chunking import split_text
from app.rag.embeddings import create_embeddings
from app.rag.pdf_loader import load_pdf
from app.rag.vectorstore import get_document_count, replace_document, search


def index_pdf(pdf_path) -> dict:
    text = load_pdf(pdf_path)
    chunks = split_text(text, chunk_size=1000, overlap=200)
    if not chunks:
        raise ValueError("No text could be read from this PDF.")
    replace_document(chunks, create_embeddings(chunks))
    return {"chunks": len(chunks), "characters": len(text)}


def search_pdf(question, top_k=3) -> list[str]:
    """Most relevant chunks, or an empty list if no PDF has been added."""
    if get_document_count() == 0:
        return []
    embedding = create_embeddings([question])[0]
    return search(embedding, top_k=top_k).get("documents", [[]])[0]
