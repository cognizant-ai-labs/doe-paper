"""Build a local vector index for the doe grounding PDFs."""

import argparse
import logging
import os
import shutil
from dataclasses import dataclass
from typing import Any

from pypdf import PdfReader

HERE = os.path.dirname(__file__)
PDF_DIR = HERE
VECTOR_STORE_DIR = os.path.join(HERE, "chroma_store")
COLLECTION_NAME = "doe_pdf_grounding"
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_TOKENS = 800
CHUNK_OVERLAP_TOKENS = 100
EMBEDDING_BATCH_SIZE = 64

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class TextChunk:
    """One retrievable chunk of PDF text with source metadata."""

    text: str
    source_filename: str
    page_number: int
    chunk_id: str


def _import_chromadb() -> Any:
    try:
        import chromadb
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency 'chromadb'. Install "
            "the project dependencies first (`uv sync`)."
        ) from exc
    return chromadb


def _missing_collection_errors(chromadb: Any) -> tuple[type[BaseException], ...]:
    """Exceptions Chroma raises when a collection does not exist.

    chromadb >= 1.0 raises its own NotFoundError (not a ValueError) from
    get_collection, e.g. when chroma_store/ exists but holds no collection.
    """

    errors: tuple[type[BaseException], ...] = (KeyError, RuntimeError, ValueError)
    not_found = getattr(getattr(chromadb, "errors", None), "NotFoundError", None)
    if isinstance(not_found, type):
        errors += (not_found,)
    return errors


def _load_embedding_model() -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency 'sentence-transformers'. Install "
            "the project dependencies first (`uv sync`)."
        ) from exc
    return SentenceTransformer(EMBEDDING_MODEL_NAME)


def _pdf_paths(pdf_dir: str = PDF_DIR) -> list[str]:
    """Return PDF paths in deterministic filename order."""

    return sorted(
        os.path.join(pdf_dir, filename)
        for filename in os.listdir(pdf_dir)
        if filename.lower().endswith(".pdf")
    )


def _extract_pages(pdf_path: str) -> list[tuple[int, str]]:
    """Extract text by page, skipping likely image-only pages."""

    pages: list[tuple[int, str]] = []
    reader = PdfReader(pdf_path)
    source_filename = os.path.basename(pdf_path)
    for page_index, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            LOGGER.warning(
                "Skipping %s page %s: text extraction failed: %s",
                source_filename,
                page_index,
                exc,
            )
            continue
        text = " ".join(text.split())
        if not text:
            LOGGER.warning(
                "Skipping %s page %s: no extractable text; OCR may be needed",
                source_filename,
                page_index,
            )
            continue
        pages.append((page_index, text))
    return pages


def _chunk_text(
    text: str,
    chunk_tokens: int,
    overlap_tokens: int,
) -> list[str]:
    """Split whitespace-tokenized text into overlapping chunks."""

    if chunk_tokens <= 0:
        raise ValueError("chunk_tokens must be positive")
    if overlap_tokens < 0 or overlap_tokens >= chunk_tokens:
        raise ValueError(
            "overlap_tokens must be >= 0 and smaller than chunk_tokens"
        )

    tokens = text.split()
    if not tokens:
        return []
    step = chunk_tokens - overlap_tokens
    chunks: list[str] = []
    for start in range(0, len(tokens), step):
        chunk = tokens[start:start + chunk_tokens]
        if chunk:
            chunks.append(" ".join(chunk))
        if start + chunk_tokens >= len(tokens):
            break
    return chunks


def load_chunks() -> list[TextChunk]:
    """Load all PDFs and return page-scoped overlapping chunks."""

    chunks: list[TextChunk] = []
    pdf_paths = _pdf_paths()
    if not pdf_paths:
        LOGGER.warning("No PDF files found in %s", PDF_DIR)
        return chunks

    for pdf_path in pdf_paths:
        source_filename = os.path.basename(pdf_path)
        pages = _extract_pages(pdf_path)
        LOGGER.info(
            "Extracted %d text pages from %s",
            len(pages),
            source_filename,
        )
        local_chunk_index = 0
        for page_number, page_text in pages:
            for page_chunk_index, chunk_text in enumerate(
                _chunk_text(page_text, CHUNK_TOKENS, CHUNK_OVERLAP_TOKENS),
                start=1,
            ):
                local_chunk_index += 1
                chunk_id = (
                    f"{source_filename}:p{page_number}:c{page_chunk_index}"
                )
                chunks.append(
                    TextChunk(
                        text=chunk_text,
                        source_filename=source_filename,
                        page_number=page_number,
                        chunk_id=chunk_id,
                    )
                )
        LOGGER.info(
            "Created %d chunks from %s",
            local_chunk_index,
            source_filename,
        )
    return chunks


def _clear_chroma_client_cache() -> None:
    """Drop Chroma's per-path client cache after deleting the store.

    Chroma reuses one client per path within a process. Without this, the
    client opened by _existing_count() would be reused after rmtree and fail
    with "attempt to write a readonly database".
    """

    try:
        from chromadb.api.client import SharedSystemClient
    except ImportError:
        return
    SharedSystemClient.clear_system_cache()


def _existing_count() -> int:
    """Return the existing Chroma count, or zero if absent."""

    if not os.path.isdir(VECTOR_STORE_DIR):
        return 0
    chromadb = _import_chromadb()
    client = chromadb.PersistentClient(path=VECTOR_STORE_DIR)
    try:
        collection = client.get_collection(COLLECTION_NAME)
    except _missing_collection_errors(chromadb):
        return 0
    return int(collection.count())


def build_index(rebuild: bool = False) -> dict[str, Any]:
    """Build or reuse the local Chroma index."""

    existing_count = _existing_count()
    if existing_count and not rebuild:
        LOGGER.info(
            "Existing index found with %d chunks; "
            "use --rebuild to recreate it",
            existing_count,
        )
        return {
            "built": False,
            "skipped": True,
            "chunk_count": existing_count,
            "path": VECTOR_STORE_DIR,
        }

    if rebuild and os.path.isdir(VECTOR_STORE_DIR):
        LOGGER.info("Removing existing vector store at %s", VECTOR_STORE_DIR)
        shutil.rmtree(VECTOR_STORE_DIR)
        _clear_chroma_client_cache()

    chunks = load_chunks()
    if not chunks:
        return {
            "built": False,
            "skipped": False,
            "chunk_count": 0,
            "path": VECTOR_STORE_DIR,
        }

    chromadb = _import_chromadb()
    model = _load_embedding_model()
    client = chromadb.PersistentClient(path=VECTOR_STORE_DIR)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    texts = [chunk.text for chunk in chunks]
    metadatas = [
        {
            "source_filename": chunk.source_filename,
            "page_number": chunk.page_number,
            "chunk_id": chunk.chunk_id,
        }
        for chunk in chunks
    ]
    ids = [chunk.chunk_id for chunk in chunks]

    for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
        end = start + EMBEDDING_BATCH_SIZE
        batch_embeddings = model.encode(
            texts[start:end],
            normalize_embeddings=True,
        ).tolist()
        collection.add(
            ids=ids[start:end],
            documents=texts[start:end],
            metadatas=metadatas[start:end],
            embeddings=batch_embeddings,
        )
        LOGGER.info(
            "Indexed chunks %d-%d of %d",
            start + 1,
            min(end, len(chunks)),
            len(chunks),
        )

    return {
        "built": True,
        "skipped": False,
        "chunk_count": len(chunks),
        "path": VECTOR_STORE_DIR,
    }


def main() -> None:
    """CLI entry point for rebuilding the doe PDF index."""

    parser = argparse.ArgumentParser(
        description="Build the doe PDF grounding vector index."
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Delete and rebuild the existing Chroma index.",
    )
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    result = build_index(rebuild=args.rebuild)
    print(result)


if __name__ == "__main__":
    main()
