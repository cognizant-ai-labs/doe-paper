# DoE Assistant — Summary

**Problem.** Planning and analysing a designed experiment (choosing a design, building a run sheet, fitting ANOVA, checking
for contaminated runs, constructing optimal designs) needs specialist statistics knowledge. General chatbots answer
confidently but without sources, and often invent aliasing structures or citations.

**Users.** Engineers, scientists and analysts who run experiments but are not full-time statisticians; students learning DoE.

**Why an agentic approach.** The questions decompose naturally into distinct specialisms (selection, construction,
randomization/bias, ANOVA, optimal design, robust diagnostics, Python implementation). A front-man (`doe`) classifies a
request, delegates to one or more specialists, and synthesises one answer. Every specialist is forced to ground claims in a
local PDF corpus through one retrieval tool and to cite `[source_filename, p.N]`, which makes answers auditable.

**What is distinctive.**
- Citation-or-silence mandate: if retrieval finds nothing, the agent must say the corpus does not cover the point
  (`doe_grounding_tool.py`, `NO_CONTEXT_NOTE`; `instructions_prefix` in `registries/doe.hocon`).
- Citations are also recorded deterministically in `sly_data["doe_citations"]`, not only in LLM prose.
- Python-only code policy, with `openai_code_interpreter` available to run and verify results.

See [architecture.md](architecture.md) for structure and [../../coded_tools/doe/README.md](../../coded_tools/doe/README.md) for setup.
