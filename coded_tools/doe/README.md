# DoE PDF Grounding

This folder contains the local retrieval layer for the `doe` NeuroSAN network. It ingests the PDFs in this directory, extracts text page by page, chunks the text, embeds each chunk with `sentence-transformers/all-MiniLM-L6-v2`, and stores the vectors in an on-disk Chroma database at `chroma_store/`.

## Setup

Follow the repository [README](../../README.md). The grounding stack (`pypdf`, `chromadb`, `sentence-transformers`)
is declared in the root `pyproject.toml` (locked in `uv.lock`); there is no separate requirements file for this folder.

The grounding PDFs live in this directory (the filenames in `SOURCE_ALIASES` in `doe_grounding_tool.py`:
Cox & Reid, *The Theory of the Design of Experiments*, and the SAS/IML 9.1 User's Guide). The vector index in `chroma_store/` is not committed; build it once after cloning (below, about 2 minutes).

## Run the network

From the repository root: `ns run`, then select `doe`.

## Tests

```bash
pytest tests/coded_tools/doe -q
```

Design docs: [docs/doe/summary.md](../../docs/doe/summary.md), [docs/doe/architecture.md](../../docs/doe/architecture.md).

## Build or Rebuild the Index

```bash
python coded_tools/doe/ingest.py --rebuild
```

Re-running without `--rebuild` is idempotent: if an index already exists, ingestion reports the existing chunk count and skips rebuilding.

## Smoke Test Retrieval

```bash
python coded_tools/doe/retriever.py
```

The NeuroSAN coded tool is `doe.doe_grounding_tool.DoeGroundingTool`. It accepts `query`, optional `k`, and optional `source_filter` as an exact PDF filename or alias `cox` or `sas`.
