# LexAEON · UAE Law AI Assistant

**A CPU-only retrieval-augmented generation app for English questions about UAE labour law.** LexAEON searches a small article library or a selected PDF, generates a short answer and checks its wording against the evidence. Each supported answer includes a page reference. No paid inference API is required.

[Quick start](#quick-start) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Sources](#corpus-and-limits) · [Deployment](#deployment)

![LexAEON answering a paraphrased question with the generated phrase highlighted and the article citation expanded](docs/screenshots/semantic.jpg)

> **General information only.** This independent demo cannot give legal advice or assess an individual case. Its English summaries may be incomplete or outdated. Verify the current official Arabic text and consult a qualified UAE lawyer before acting.

## What to try

| Ask LexAEON | What to check |
| --- | --- |
| What is the maximum length of a workweek? | Semantic retrieval matches the working-hours article even though the word “workweek” is absent from the library. |
| How long is the notice period? | Expand the citation and follow the link to the official PDF. |
| What is the notice period for an apartment lease? | The employment provisions cannot support a housing answer. The assistant declines without adding citations. |
| A question about your own text PDF | In local mode, attach a non-sensitive PDF. Check the filename, page number and passage. Switch sources to test isolation. |

<details>
<summary>More screenshots from the running application</summary>

![Desktop workspace with the source selector and suggested questions](docs/screenshots/desktop.jpg)

| Mobile answer with a citation | Out-of-scope question |
| --- | --- |
| ![Local Llama 3.1 result](docs/screenshots/mobile-answer.jpg) | ![Compact model abstention](docs/screenshots/abstention.jpg) |

[Desktop citation using the optional Ollama configuration](docs/screenshots/citation.jpg)
</details>

## Quick start

Use **Python 3.11** and run commands from the repository root. The frontend is plain HTML, CSS and JavaScript, served by FastAPI.

```bash
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on Linux and macOS. Then run the compact CPU configuration.

```bash
python -m pip install -r backend/requirements-compact.txt
python -m backend.download_models
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --workers 1
```

Open [the assistant](http://127.0.0.1:8000/app), [health status](http://127.0.0.1:8000/health) or [interactive API docs](http://127.0.0.1:8000/docs). After installation on Windows, [Start-LexAEON.cmd](Start-LexAEON.cmd) verifies the files and restarts the local app. Keep the server running while using the browser.

The [downloader](backend/download_models.py) retrieves about 120 MB of quantized weights and tokenizers for [MiniLM-L6-v2](https://huggingface.co/Xenova/all-MiniLM-L6-v2) and [FLAN-T5 Small](https://huggingface.co/Xenova/flan-t5-small). Revisions and SHA-256 digests are pinned. Once the files are cached, compact inference runs offline. Only following external references requires internet access.

## Architecture

```mermaid
flowchart TD
    UI["Browser · responsive chat and citations"] --> API["FastAPI · validate request"]
    API --> Scope{"Selected source"}
    Scope -->|Library| Notes["Article summaries and references"]
    Scope -->|Local PDF| PDF["pypdf · pages and numbered sections"]
    Notes --> Embed["MiniLM · normalized 384-dimensional vectors"]
    PDF --> Embed
    Embed --> Index["FAISS · separate index per source"]
    API --> Query["Embed the question"]
    Query --> Search["Cosine similarity search"]
    Index --> Search
    Search --> Check{"Evidence supports the question?"}
    Check -->|No| Decline["Abstain without sources"]
    Check -->|Yes| Generate["FLAN-T5 Small · decode an answer phrase"]
    Generate --> Match{"Matches source and preserves constraints?"}
    Match -->|Yes| Verified["Highlight the answer in context"]
    Match -->|No| Extract["Return the eligible passage directly"]
    Verified --> Cite["Attach stored page and source"]
    Extract --> Cite
    Cite --> UI
    Decline --> UI
```

**Retrieval.** The [vector store](backend/services/vector_store.py) uses FAISS inner-product search over unit vectors. Term coverage and article constraints filter the results. For a library paraphrase, a missing word can be accepted when the top passage has a clear lead and the missing word independently matches its title. Numeric qualifiers stay mandatory. The thresholds are heuristics and do not estimate legal accuracy.

**Generation.** [ONNX Runtime](backend/services/compact.py) runs the encoder and autoregressive decoder locally. The [answer service](backend/services/llm_service.py) checks the generated phrase against the leading sentence of the selected evidence, including digits, negations and bounds. The interface highlights a verified phrase in its context. Unmatched output is discarded. With eligible evidence, the fallback is an extractive response. Without sufficient evidence the API returns an empty source list.

**Limitations.** Matching text cannot establish legal applicability. The system can miss paraphrases, retrieve an incomplete passage or misunderstand an exception. Ask one self-contained question at a time. Chat history is navigation only. The demo does not search all UAE legislation or automatically track amendments.

## Evaluation

The same workweek question was tested in two modes. Keyword-only retrieval declined. Compact retrieval returned Article 17, page 15, and a generated phrase verified against the selected summary. The [test suite](tests/test_app.py) also checks two PDFs containing conflicting values, expiry, unsupported questions, malformed files, fabricated model output and disabled public uploads.

| Local measurement | Result |
| --- | --- |
| Compact library index | 10 passages × 384 dimensions |
| Peak Uvicorn working set | 277.3 MiB on Windows, one worker |
| Short concurrency check | 12 requests across four clients, all HTTP 200 |
| Inference API keys | None |

These are local smoke-test results. Linux memory use, cold starts and response times on a shared host can differ. The sample size is too small for a general accuracy claim.

```powershell
python -m pip check
$env:TEST_COMPACT = "1"
python -m unittest discover -s tests -v
python tests/smoke.py
```

On Linux use `TEST_COMPACT=1 python -m unittest discover -s tests -v`. The [smoke test](tests/smoke.py) needs a running compact server. [GitHub Actions](.github/workflows/test.yml) installs the compact dependencies and runs the model tests on Ubuntu. The optional PyTorch integration test runs separately in the hybrid environment.

## Configuration

Set environment variables or copy [the example](backend/.env.example) to a private `backend/.env`. Restart the server after changing settings. Use separate virtual environments for these profiles.

| Profile | Installation | Behaviour |
| --- | --- | --- |
| `LEX_RETRIEVAL=compact` | [Compact requirements](backend/requirements-compact.txt) and model download | MiniLM-L6, FAISS and FLAN-T5 on CPU |
| `LEX_RETRIEVAL=hybrid` | [AI requirements](backend/requirements-ai.txt) | Original multilingual MiniLM-L12 and FAISS. Optionally run [Ollama](https://ollama.com/) locally, pull `llama3.1` and set `LEX_OLLAMA=true` for constrained passage selection. |
| `LEX_RETRIEVAL=keyword` | [Base requirements](backend/requirements.txt) | Lexical control for testing without neural models |

The default follows installed dependencies, preferring compact, then hybrid, then keyword. Set `TEST_AI=1` in the hybrid environment to test the original embeddings. Keep one worker because upload indexes live in process memory. The Windows launcher enables local PDF uploads. Set `LEX_UPLOADS=false` for internet-facing deployments.

## Corpus and limits

The [library](backend/library.json) contains ten manually prepared English summaries of six articles in [Federal Decree-Law No. 33 of 2021 on labour relations](https://uaelegislation.gov.ae/en/legislations/1541). It covers selected private-sector topics only. Article links point to the English PDF. Page numbers can change with revisions.

| Topic | Reference |
| --- | --- |
| Probation | [Article 9 · p. 9](https://uaelegislation.gov.ae/en/legislations/1541/download#page=9) |
| Working hours | [Article 17 · p. 15](https://uaelegislation.gov.ae/en/legislations/1541/download#page=15) |
| Annual leave | [Article 29 · pp. 20–21](https://uaelegislation.gov.ae/en/legislations/1541/download#page=20) |
| Sick leave | [Article 31 · p. 23](https://uaelegislation.gov.ae/en/legislations/1541/download#page=23) |
| Termination notice | [Article 43 · p. 30](https://uaelegislation.gov.ae/en/legislations/1541/download#page=30) |
| End-of-service gratuity | [Article 51 · p. 34](https://uaelegislation.gov.ae/en/legislations/1541/download#page=34) |

- Source updates are manual. Review the official article, update the summary and page, add a retrieval test and restart the server to rebuild the in-memory index.
- [PDF processing](backend/services/document_processor.py) accepts a text PDF up to 5 MiB, 50 pages and 300 passages. Scanned pages require prior OCR. Complex layouts and tables can disrupt text order.
- Each upload receives an unlisted random ID. Anyone with that ID can query it until expiry. The cache holds up to eight uploads for up to 30 minutes of access. Expired entries are purged on cache access. Restarting clears the cache. Chat history lives only in the page.
- Use public, non-sensitive material. The server parses files locally and the optional model runs on loopback. The service has no user authentication or sandboxed PDF parser. Public deployments should keep uploads disabled.

## API

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Retrieval mode, model load state, feature flags and library size |
| `GET /api/documents` | Public article notes only |
| `POST /api/documents/upload` | Multipart field `file` returns a temporary document ID |
| `POST /api/chat/message` | Question, optional conversation ID and zero or one document ID |
| `POST /api/chat/message/stream` | Server-sent content, sources and completion events after validation |

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/chat/message -Method Post -ContentType application/json -Body '{"message":"What are the standard working hours?","document_ids":["library"]}'
```

Responses include `answer`, `sources`, `mode` and `retrieval`. A verified FLAN-T5 phrase also has a `context` field with the surrounding text. If the document expires, the API returns 404 and never silently switches the question to the library.

## Deployment

[render.yaml](render.yaml) configures a single [Render Free web service](https://render.com/docs/free) with actual compact inference, one worker and uploads disabled. Model downloads run at build time. Startup runs both models before the health endpoint becomes available.

1. Connect the reviewed GitHub repository to a [Render Blueprint](https://render.com/docs/blueprint-spec). Confirm the free compute plan, usage limits and billing settings before creating it.
2. Confirm `/health` reports `compact`, `model_loaded: true`, `flan-t5-small` and `uploads: false`.
3. Run `python tests/smoke.py https://YOUR-SERVICE.onrender.com --public` with the assigned URL. This tests the page, real inference, citation, refusal and upload policy.

The [free compute plan](https://render.com/docs/compute-plans) has 512 MB RAM and 0.1 CPU. Idle services sleep after 15 minutes. For a no-spend demo, use a free workspace without a payment method. Bandwidth and build usage above included allowances can incur charges when billing is enabled. No external inference service is needed.
