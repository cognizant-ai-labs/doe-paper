# DoE Assistant

Source code for the DoE Assistant: a [Neuro SAN](https://github.com/cognizant-ai-lab/neuro-san-studio) multi-agent
network that helps plan and analyse designed experiments. A front-man agent (`doe`) classifies each request and delegates
to specialists for design selection, design construction, randomization and bias, ANOVA, optimal design, robust
diagnostics, and Python implementation. Every specialist grounds its claims in a local PDF corpus through one retrieval
tool, `doe_grounding_tool`, and cites `[source_filename, p.N]`.

| Path | What it is |
| --- | --- |
| [registries/doe.hocon](registries/doe.hocon) | The agent network: agents, prompts, tools |
| [coded_tools/doe/](coded_tools/doe/) | `doe_grounding_tool` (retrieval coded tool), PDF ingest, and the PDF corpus |
| [docs/doe/](docs/doe/) | [Summary](docs/doe/summary.md), [architecture](docs/doe/architecture.md), [sample test queries](docs/doe/sample_queries.md) |
| [tests/coded_tools/doe/](tests/coded_tools/doe/) | Unit tests for the coded tool and the network wiring |

The project was created with `ns init` from
[neuro-san-studio](https://github.com/cognizant-ai-lab/neuro-san-studio#create-a-new-python-project), so it also
contains the starter networks `ns init` installs (Agent Network Designer, `music_nerd`, and their support files).
The DoE network does not depend on them.

## Setup

Requires Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
git clone https://github.com/cognizant-ai-labs/doe-paper.git
cd doe-paper
uv sync                                   # creates .venv with the locked dependencies
source .venv/bin/activate
cp .env.example .env                      # then put your OPENAI_API_KEY in .env
python coded_tools/doe/ingest.py --rebuild   # build the PDF vector index (about 2 minutes, once)
```

The first run downloads the `all-MiniLM-L6-v2` embedding model (about 90 MB) from Hugging Face.

The default LLM is OpenAI `gpt-5.2` ([config/llm_config.hocon](config/llm_config.hocon)). The network also uses
OpenAI's code interpreter tool to run Python, so an OpenAI key is needed even if you switch the main model.

## Run

```bash
ns run
```

- nsflow UI: <http://localhost:4173>. Select the `doe` network; sample queries are listed in the UI.
- HTTP API: `POST http://localhost:8080/api/v1/doe/streaming_chat` with body `{"user_message": {"text": "..."}}`.

Use `ns run --server-http-port <port> --nsflow-port <port>` if the default ports are taken.

## Test

Unit tests:

```bash
uv run pytest tests/coded_tools/doe -q
```

End-to-end: [docs/doe/sample_queries.md](docs/doe/sample_queries.md) has 10 self-contained queries, each with
independently computed expected answers and the known weaknesses observed in testing.

## License

Code: Apache 2.0, see [LICENSE.txt](LICENSE.txt). The PDFs in `coded_tools/doe/` are third-party documents and are
not covered by this license.
