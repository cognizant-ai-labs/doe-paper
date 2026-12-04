# DoE Assistant — Architecture

Network file: `registries/doe.hocon` (registered in `registries/manifest.hocon`).
Shared config: `registries/aaosa.hocon` (`aaosa_call`, `aaosa_instructions`), `config/llm_config.hocon` (LLM).

## Agent hierarchy

```
doe  (front-man, aaosa; classifies, delegates, synthesises; does no specialist work)
├── design_selector      – which design family fits (Cox & Reid ch. 3–8)
├── design_constructor   – concrete run layouts, generators, aliasing (ch. 4–7, App. B)
├── randomization_bias   – randomization schemes, bias, causality (ch. 1–2)
├── analysis_anova       – linear-model / ANOVA analysis (ch. 3, 5, App. A)
├── optimal_design       – D-/A-/… optimal designs (ch. 7)
├── python_coder         – runnable Python implementations (SAS/IML → NumPy idioms)
├── robust_diagnostics   – outliers / robust regression (Forward Search)
├── doe_grounding_tool   – CodedTool: PDF retrieval (shared by every agent above)
├── openai_code_interpreter  – toolbox: run/verify Python (front-man only)
└── read_file            – toolbox: ingest attached files (front-man only)
```

The hierarchy is flat by design (one level of specialists): the specialisms are independent and the network is the subject
of a submitted paper, so topology and prompts are deliberately unchanged. Delegation is wired in the HOCON `tools` lists;
`tests/coded_tools/doe/test_doe_grounding_tool.py::test_hocon_parses_and_delegation_is_wired` checks every referenced tool exists.

## Data flow

1. User query → `doe`. 2. `doe` asks clarifying questions if under-specified, then calls specialists.
3. Each specialist calls `doe_grounding_tool` (query, optional `k`, `source_filter` alias).
4. The tool retrieves from Chroma (vector, `all-MiniLM-L6-v2`) and falls back to lexical PDF-chunk scoring if the vector
   stack is unavailable (`retriever.py`). Returns excerpts + `[file, p.N]` citations.
5. Specialist answers → `doe` synthesises the final answer.

## sly_data

| Key | Written by | Exposed |
|---|---|---|
| `doe_citations` | `DoeGroundingTool` (deduplicated list) | `doe` `allow`: `to_upstream` and `from_downstream` only |

No other sly_data keys leave the network. No credentials or user data appear in prompts.

## Coded tool

`coded_tools/doe/`: `doe_grounding_tool.py` (tool class `DoeGroundingTool`), `retriever.py` (vector + lexical
retrieval), `ingest.py` (PDF → page-scoped chunks → Chroma). Errors (no index, bad input, unexpected failure) return an
`error` field rather than raising; empty retrieval returns a `note` telling the agent not to invent citations.

## Extending

- New domain: replace the PDFs in `coded_tools/doe/`, re-run ingest, update `SOURCE_ALIASES` and the specialist prompts.
- New specialist (e.g. mixture designs): add an agent in the HOCON, add it to `doe`'s `tools`, give it `doe_grounding_tool`.
