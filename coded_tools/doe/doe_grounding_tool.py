"""NeuroSAN coded tool wrapper for doe PDF grounding retrieval.

Every specialist in the ``doe`` network calls this tool to ground claims in the
local PDF corpus. Besides returning excerpts to the calling agent, the tool
records the citations it produced in ``sly_data["doe_citations"]`` so the
front-man (and the client) can read a deduplicated, un-paraphrased citation list
instead of relying on the LLM to relay it.
"""

import logging
from typing import Any
from typing import Dict
from typing import Union

from neuro_san.interfaces.coded_tool import CodedTool

try:
    from .retriever import retrieve
except ImportError:  # Allows ad hoc PYTHONPATH=coded_tools imports.
    from doe.retriever import retrieve

SOURCE_ALIASES = {
    "cox": "The Theory of the Design of Experiments.pdf",
    "cox reid": "The Theory of the Design of Experiments.pdf",
    "cox & reid": "The Theory of the Design of Experiments.pdf",
    "theory": "The Theory of the Design of Experiments.pdf",
    "design theory": "The Theory of the Design of Experiments.pdf",
    "sas": "SAS_IML_9_1_Users_Guide.pdf",
    "sas iml": "SAS_IML_9_1_Users_Guide.pdf",
    "iml guide": "SAS_IML_9_1_Users_Guide.pdf",
}


DEFAULT_K = 5
MAX_K = 20
CITATIONS_KEY = "doe_citations"
NO_CONTEXT_NOTE = (
    "No relevant context was found in the local DoE PDF corpus for this "
    "query. State that the corpus does not cover the point; do not invent "
    "citations."
)


class DoeGroundingTool(CodedTool):
    """Retrieve grounded context snippets from the doe PDF index.

    Args:
      query: Retrieval query. Required.
      k: Number of chunks to return. String or int; default 5, capped at 20.
      source_filter: Optional exact PDF filename or alias: cox (Cox & Reid,
        The Theory of the Design of Experiments) or sas (SAS/IML guide).

    Side effect:
      Appends the returned citations (deduplicated, order preserved) to
      ``sly_data["doe_citations"]``.
    """

    @staticmethod
    def _source_filter(value: Any) -> str | None:
        """Resolve a user-supplied alias to an exact PDF filename."""

        source_filter = str(value or "").strip()
        if not source_filter:
            return None
        return SOURCE_ALIASES.get(source_filter.lower(), source_filter)

    @staticmethod
    def _k(value: Any) -> int:
        """Coerce ``k`` to an int in [1, MAX_K]; fall back to DEFAULT_K."""

        try:
            return min(MAX_K, max(1, int(value or DEFAULT_K)))
        except (TypeError, ValueError):
            return DEFAULT_K

    @staticmethod
    def _record_citations(
        sly_data: Dict[str, Any], citations: list[str]
    ) -> None:
        """Merge citations into sly_data without duplicates."""

        existing = sly_data.setdefault(CITATIONS_KEY, [])
        for citation in citations:
            if citation not in existing:
                existing.append(citation)

    async def async_invoke(
        self,
        args: Dict[str, Any],
        sly_data: Dict[str, Any],
    ) -> Union[Dict[str, Any], str]:
        logger = logging.getLogger(self.__class__.__name__)
        query = str(args.get("query", "")).strip()
        if not query:
            return {"error": "Missing required input: query"}

        k = self._k(args.get("k"))
        source_filter = self._source_filter(args.get("source_filter"))
        try:
            results = retrieve(query=query, k=k, source_filter=source_filter)
        except RuntimeError as exc:
            return {
                "error": str(exc),
                "rebuild_command": (
                    "python coded_tools/doe/ingest.py --rebuild"
                ),
            }
        except Exception as exc:  # pylint: disable=broad-exception-caught
            logger.exception("DoeGroundingTool retrieval failed")
            return {"error": f"Retrieval failed: {exc}"}

        citations: list[str] = []
        context_parts: list[str] = []
        for index, result in enumerate(results, start=1):
            citation = (
                f"[{result['source_filename']}, p.{result['page_number']}]"
            )
            if citation not in citations:
                citations.append(citation)
            context_parts.append(
                f"Excerpt {index} {citation} "
                f"score={result['score']}\n{result['text']}"
            )

        self._record_citations(sly_data, citations)
        context = "\n\n".join(context_parts)
        logger.info(
            "DoeGroundingTool query=%r k=%d source_filter=%r hits=%d",
            query,
            k,
            source_filter,
            len(results),
        )
        response: Dict[str, Any] = {
            "query": query,
            "source_filter": source_filter,
            "context": context,
            "citations": citations,
            "results": results,
        }
        if not results:
            response["note"] = NO_CONTEXT_NOTE
        return response
