"""Retrieve grounded excerpts from the local doe PDF vector index."""

import logging
import re
from functools import lru_cache
from typing import Any

try:
    from .ingest import COLLECTION_NAME
    from .ingest import EMBEDDING_MODEL_NAME
    from .ingest import VECTOR_STORE_DIR
    from .ingest import _import_chromadb
    from .ingest import _load_embedding_model
    from .ingest import _missing_collection_errors
    from .ingest import load_chunks
except ImportError:  # Allows `python retriever.py` from this directory.
    from ingest import COLLECTION_NAME
    from ingest import EMBEDDING_MODEL_NAME
    from ingest import VECTOR_STORE_DIR
    from ingest import _import_chromadb
    from ingest import _load_embedding_model
    from ingest import _missing_collection_errors
    from ingest import load_chunks

LOGGER = logging.getLogger(__name__)
WORD_RE = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    "the", "and", "for", "are", "with", "what", "how", "that", "this",
    "from", "into", "about", "only", "when", "then", "than", "have",
    "has", "had", "was", "were", "will", "would", "could", "should",
    "there", "their", "them", "they", "you", "your", "its", "can",
}


@lru_cache(maxsize=1)
def _model() -> Any:
    """Load the embedding model once per process."""

    LOGGER.info("Loading embedding model %s", EMBEDDING_MODEL_NAME)
    return _load_embedding_model()


@lru_cache(maxsize=1)
def _collection() -> Any:
    """Open the persisted Chroma collection."""

    chromadb = _import_chromadb()
    client = chromadb.PersistentClient(path=VECTOR_STORE_DIR)
    try:
        collection = client.get_collection(COLLECTION_NAME)
    except _missing_collection_errors(chromadb) as exc:
        raise RuntimeError(
            "No doe grounding index found. Run "
            "`python coded_tools/doe/ingest.py --rebuild` first."
        ) from exc
    if collection.count() == 0:
        raise RuntimeError(
            "The doe grounding index is empty. Run "
            "`python coded_tools/doe/ingest.py --rebuild` first."
        )
    return collection


@lru_cache(maxsize=1)
def _lexical_chunks() -> tuple[Any, ...]:
    """Load PDF chunks once for no-Chroma fallback retrieval."""

    return tuple(load_chunks())


def _tokens(text: str) -> list[str]:
    """Return lowercase content tokens for lexical fallback scoring."""

    return [
        token
        for token in WORD_RE.findall(text.lower())
        if len(token) > 2 and token not in STOP_WORDS
    ]


def _lexical_retrieve(
    query: str,
    k: int,
    source_filter: str | None,
    reason: str,
) -> list[dict[str, Any]]:
    """Dependency-light fallback that still returns page-cited PDF chunks."""

    query_terms = set(_tokens(query))
    if not query_terms:
        return []

    scored: list[tuple[float, Any]] = []
    for chunk in _lexical_chunks():
        if source_filter and chunk.source_filename != source_filter:
            continue
        chunk_terms = _tokens(chunk.text)
        if not chunk_terms:
            continue
        overlap = sum(1 for term in chunk_terms if term in query_terms)
        if not overlap:
            continue
        unique_overlap = len(query_terms.intersection(chunk_terms))
        score = (
            (unique_overlap / len(query_terms))
            + (overlap / len(chunk_terms))
        )
        scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    LOGGER.warning("Using lexical PDF fallback for doe retrieval: %s", reason)
    return [
        {
            "text": chunk.text,
            "source_filename": chunk.source_filename,
            "page_number": chunk.page_number,
            "chunk_id": chunk.chunk_id,
            "score": round(score, 4),
            "retrieval_mode": "lexical_fallback",
        }
        for score, chunk in scored[:k]
    ]


def _vector_retrieve(
    query: str,
    k: int,
    source_filter: str | None,
) -> list[dict[str, Any]]:
    """Return Chroma vector hits for a normalized query."""

    collection = _collection()
    query_embedding = _model().encode(
        [query],
        normalize_embeddings=True,
    ).tolist()[0]
    where = {"source_filename": source_filter} if source_filter else None
    raw = collection.query(
        query_embeddings=[query_embedding],
        n_results=k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    documents = raw.get("documents", [[]])[0]
    metadatas = raw.get("metadatas", [[]])[0]
    distances = raw.get("distances", [[]])[0]
    results: list[dict[str, Any]] = []
    for text, metadata, distance in zip(documents, metadatas, distances):
        score = 1.0 - float(distance)
        results.append(
            {
                "text": text,
                "source_filename": str(metadata.get("source_filename", "")),
                "page_number": int(metadata.get("page_number", 0) or 0),
                "chunk_id": str(metadata.get("chunk_id", "")),
                "score": round(score, 4),
                "retrieval_mode": "vector",
            }
        )
    return results


def retrieve(
    query: str,
    k: int = 5,
    source_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Return top-k grounded PDF chunks for a query.

    Args:
        query: Natural-language retrieval query.
        k: Number of chunks to return.
        source_filter: Optional exact PDF filename to restrict results.

    Returns:
        Dictionaries with text, source_filename, page_number, chunk_id, and
        score. The score is derived from Chroma cosine distance.
    """

    query = query.strip()
    if not query:
        return []
    k = max(1, int(k or 5))

    try:
        results = _vector_retrieve(query, k, source_filter)
    except (ImportError, RuntimeError, ValueError, OSError) as exc:
        results = _lexical_retrieve(query, k, source_filter, str(exc))
    LOGGER.info(
        "retrieve query=%r k=%d source_filter=%r hits=%d",
        query,
        k,
        source_filter,
        len(results),
    )
    return results


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    sample_query = "aliasing structure of a fractional factorial"
    for index, item in enumerate(retrieve(sample_query, k=5), start=1):
        citation = f"[{item['source_filename']}, p.{item['page_number']}]"
        print(f"{index}. score={item['score']} {citation}")
        print(item["text"][:700].replace("\n", " "))
        print()
