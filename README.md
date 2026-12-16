# Financial API Intelligence Agent

A Python pipeline for turning financial API documentation into a structured, bilingual API catalog. The current live adapter targets the Financial Modeling Prep (FMP) Playground. The offline demo uses entirely fictional endpoints and requires no credentials.

## Highlights

- Browser-based API discovery and deduplication with Playwright
- Deterministic extraction of endpoint paths, parameters and response keys
- Optional authenticated response inspection, without persisting response values
- Schema-constrained LLM enrichment of Chinese names and descriptions
- Checkpointed batch processing, bounded concurrency and failed-extraction retry
- Validation of record coverage and preservation of extracted facts
- Excel export with a module overview and one worksheet per module

## Architecture

```mermaid
flowchart LR
    A[Documentation navigation] --> B[API discovery]
    B --> C[Deterministic extraction]
    C --> D[Metadata checkpoints]
    D --> E[LLM semantic enrichment]
    D --> F[Validation]
    E --> F
    F -->|Pass| G[Excel catalog]
    F -->|Fail| H[Review and retry]
```

The LLM is responsible for semantic enrichment only. Source annotations are conservative hypotheses, not verified vendor lineage. `skills/` contains human-readable stage specifications; the Python modules implement the workflow directly rather than dynamically loading these specifications.

## Quick start

Python 3.11+ recommended. From the repository root:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python agent.py --demo
```

Open `output/demo_catalog.xlsx` and `output/demo_validation.json`. The demo exercises the data models, validator and Excel writer with two synthetic records; it does not simulate a live browser or LLM call.

## Live adapter (optional)

Only use documentation and API access that you are authorized to access. Check the provider's terms and rate limits before running a collection job.

```bash
python -m playwright install chromium
# Linux may additionally require: python -m playwright install-deps chromium
# Copy .env.example to .env and fill in your own credentials locally.
python agent.py --mode company_search
```

| Setting | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Required for live semantic enrichment |
| `config.yaml` | Seed URL, batch size, concurrency, timeout, checkpoint reuse |

Other modes: `forex`, `all`, `retry_failed`. Start with the small company-search scope; full discovery and enrichment may incur significant API costs. After a successful `retry_failed`, rerun the intended scope to complete analysis. Delete local `data/` or disable `resume` to refresh stale checkpoints. The current extractor targets GET endpoints and observed top-level response keys; it is not a complete OpenAPI parser. Site layout changes, authorization and sample availability can affect extraction. Live end-to-end behavior is not certified by offline tests.

## Tests

```bash
python -m pip install pytest
python -m pytest -q
```

## Repository layout

```text
agent.py           CLI and orchestration
config.yaml        Runtime configuration
src/               Discovery, extraction, enrichment, validation, export
skills/            Stage specifications
tests/             Offline regression tests
.github/workflows/ CI test workflow
```

## Security and data handling

Never commit `.env`, generated catalogs, checkpoints, logs or licensed response data. Use your own credentials. Live mode sends extracted documentation metadata to the configured LLM service; review your data-sharing permissions before using it. Raw response values are not persisted by the extractor. Generated files remain local and are ignored by Git. The project is not affiliated with or endorsed by FMP. No third-party dataset is distributed here.

## 中文简介

本项目将金融 API 文档转化为结构化中文接口目录，采用确定性采集、LLM 语义加工、事实一致性校验和 Excel 导出的分阶段设计。离线演示使用虚构数据，无需密钥；在线适配器目前针对 FMP Playground，并受网站结构、接口权限及服务条款限制。

## Usage rights

No open-source license is granted by this repository. Confirm ownership and permission before publishing or adding a license.
