"""Index a PDF from the command line: python -m app.rag.ingest file.pdf"""

import sys

from app.rag.rag_tool import index_pdf

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.rag.ingest path/to/file.pdf")
    print(index_pdf(sys.argv[1]))
