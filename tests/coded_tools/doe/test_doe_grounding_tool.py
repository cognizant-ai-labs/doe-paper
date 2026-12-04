"""Basic tests for the doe grounding coded tool, ingest chunking and HOCON wiring."""

import asyncio
import os
from unittest.mock import patch

import pytest
from pyhocon import ConfigFactory

from coded_tools.doe import doe_grounding_tool as tool_mod
from coded_tools.doe.ingest import _chunk_text

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
HIT = {
    "text": "Aliasing in fractional factorials...",
    "source_filename": "The Theory of the Design of Experiments.pdf",
    "page_number": 42,
    "chunk_id": "c1",
    "score": 0.8,
    "retrieval_mode": "vector",
}


def _run(args, sly_data=None):
    sly = {} if sly_data is None else sly_data
    return asyncio.run(tool_mod.DoeGroundingTool().async_invoke(args, sly)), sly


def test_missing_query_returns_error():
    result, _ = _run({})
    assert "query" in result["error"]


def test_success_records_citations_in_sly_data():
    with patch.object(tool_mod, "retrieve", return_value=[HIT, HIT]) as mock:
        result, sly = _run({"query": "aliasing", "k": "3", "source_filter": "cox"})
    assert mock.call_args.kwargs["k"] == 3
    assert mock.call_args.kwargs["source_filter"] == "The Theory of the Design of Experiments.pdf"
    assert result["citations"] == ["[The Theory of the Design of Experiments.pdf, p.42]"]
    assert sly["doe_citations"] == result["citations"]


def test_no_results_adds_note():
    with patch.object(tool_mod, "retrieve", return_value=[]):
        result, sly = _run({"query": "nothing"})
    assert "does not cover" in result["note"]
    assert sly.get("doe_citations", []) == []


def test_runtime_error_gives_rebuild_hint():
    with patch.object(tool_mod, "retrieve", side_effect=RuntimeError("no index")):
        result, _ = _run({"query": "x"})
    assert result["error"] == "no index"
    assert "ingest.py --rebuild" in result["rebuild_command"]


def test_unexpected_error_is_contained():
    with patch.object(tool_mod, "retrieve", side_effect=OSError("disk")):
        result, _ = _run({"query": "x"})
    assert "Retrieval failed" in result["error"]


@pytest.mark.parametrize("raw,expected", [(None, 5), ("abc", 5), ("0", 1), (-3, 1), ("500", 20), ("7", 7)])
def test_k_is_clamped(raw, expected):
    assert tool_mod.DoeGroundingTool._k(raw) == expected


def test_chunk_text_overlap_and_validation():
    chunks = _chunk_text(" ".join(str(i) for i in range(10)), 4, 1)
    assert chunks[0].split() == ["0", "1", "2", "3"]
    assert chunks[1].split()[0] == "3"
    with pytest.raises(ValueError):
        _chunk_text("a b c", 4, 4)


def test_hocon_parses_and_delegation_is_wired():
    text = open(os.path.join(REPO_ROOT, "registries/doe.hocon"), encoding="utf-8").read()
    config = ConfigFactory.parse_string(text, basedir=REPO_ROOT)
    names = {t["name"] for t in config["tools"]}
    for agent in config["tools"]:
        for child in agent.get("tools", []):
            assert child in names, f"{agent['name']} -> unknown tool {child}"
    assert config["tools"][0]["name"] == "doe"


def test_missing_collection_errors_include_chroma_not_found():
    chromadb = pytest.importorskip("chromadb")
    from coded_tools.doe.ingest import _missing_collection_errors

    errors = _missing_collection_errors(chromadb)
    assert chromadb.errors.NotFoundError in errors
    assert ValueError in errors


def test_source_aliases_only_name_shipped_pdfs():
    pdf_dir = os.path.join(REPO_ROOT, "coded_tools", "doe")
    shipped = {name for name in os.listdir(pdf_dir) if name.lower().endswith(".pdf")}
    assert set(tool_mod.SOURCE_ALIASES.values()) == shipped
