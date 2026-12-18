# Ground Check

[Live demo](https://ground-check-fq34.onrender.com/) · [Test cases](https://ground-check-fq34.onrender.com/#tests) · [Reference policy](https://ground-check-fq34.onrender.com/#policy) · [Interactive architecture](https://ground-check-fq34.onrender.com/#architecture)

Ground Check evaluates a support answer one claim at a time. It shows which statements the policy supports, which conflict with it, and where evidence is missing. Expand a claim to read the policy excerpt behind its verdict.

**Try it in the browser.** Open the [Answer Evaluator](https://ground-check-fq34.onrender.com/#evaluator), choose **Load example → Partially Supported**, and select **Evaluate**. Use fictional data on the public demo. The first request after inactivity can take longer.

**Try it without an API key.** From the repository root, run the seven offline examples with Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```sh
uv run --locked python -m grounded --demo
```

## Example evaluation

**Question** — How long does a refund take, and will I receive store credit?

**AI answer** — Refunds take 7 business days. Lamp returns earn store credit.

| Extracted claim | Verdict | Evidence from the [policy](data/policies/returns.txt) |
| --- | --- | --- |
| Refunds take 7 business days. | `SUPPORTED` | “Refunds take 7 business days.” |
| Lamp returns earn store credit. | `UNSUPPORTED` | The policy says nothing about store credit. |

**50% · Partially Supported.** One of the two claims has evidence. The policy's silence on store credit leaves that claim unsupported. A claim that refunds take *two* business days would instead be contradicted by the seven-day rule.

## Deployed architecture

One Render web service serves the compiled React frontend and runs FastAPI and LangGraph. React runs in the browser. The server makes the OpenRouter request and keeps the API key in its environment.

```mermaid
flowchart TB
    subgraph Client["Browser"]
        UI["React + TypeScript"]
        Store[("Custom rules in browser storage")]
        Store -->|Manual evaluations| UI
    end

    subgraph Server["Render · one Python web service"]
        API["FastAPI + Pydantic"]
        Files["Built-in policy and test fixtures"]
        Core["Python checker + LangGraph"]
        Adapter["OpenRouter adapter · HTTPX"]
        Files --> API
        API -->|Reference and answer| Core
        Core -->|Validated report| API
        Core --> Adapter
        Adapter -->|Structured decisions| Core
    end

    UI -->|Question, answer and optional rules| API
    API -->|JSON report or error| UI
    Adapter -->|Policy statements and claims| LLM["OpenRouter · GLM-5.3 Free"]
    LLM -->|Verdicts, citation IDs and explanation| Adapter
```

The browser sends the **question** to FastAPI for context. It does not enter the model prompt or score. The model receives the extracted claims and the full policy, including any rules added for that manual evaluation. There is no vector database or separate retrieval service.

## Live evaluation workflow

The [API adapter](src/grounded_api/service.py) calls `check(request, judge, max_attempts=1, require_explanation=True)`. Python prepares the claims before the graph starts. The [LangGraph workflow](src/grounded/graph.py) has two nodes, `verify` and `report`.

```mermaid
flowchart TD
    Manual["Evaluate · question and answer"] --> Input["Validate input and load the policy"]
    Test["Run Test · named fixture"] --> Input
    Input -->|Invalid| Error["Return an error without a score"]
    Input -->|Valid| Split["Split answer into claims and index policy statements"]
    Split --> Verify

    subgraph Graph["LangGraph · web execution"]
        Verify["verify · send all claims in one model request"]
        Verify --> Checks{"Do decisions, citations and explanation pass validation?"}
        Checks -->|Yes| Report["report · compute score and check required facts"]
    end

    Verify -->|Provider failure| Error
    Checks -->|Invalid evidence or no retry left| Error
    Checks -->|Eligible format or explanation failure, once| Verify
    Report --> Label["FastAPI derives the overall verdict"]
    Label -->|Manual| Show["Display score, explanation and expandable evidence"]
    Label -->|Test| Compare["Compare ordered verdicts and percentage with fixture"]
    Compare -->|Pass or fail| Show
```

1. **Validate and prepare.** [Pydantic](src/grounded/models.py) checks input types and limits. [Python](src/grounded/checker.py) splits sentences and some independent clauses. The web form accepts up to 2,000 question characters and 4,000 answer characters. The checker accepts up to 40 claims and 300 policy statements.
2. **Judge the batch.** The [provider](src/grounded/provider.py) sends one structured request. The model returns a decision for each claim, an evidence index where applicable, and a short explanation. It has no tools.
3. **Check the response.** Python checks the schema, claim order, citation bounds, word overlap, quantities and negation. It retrieves each quotation directly from the indexed policy. It also checks the explanation for unexpected numbers and attempts to supply a score.
4. **Calculate and display.** Python calculates the fraction and adds the count to the explanation. FastAPI adds the overall verdict. Editing the inputs or changing rules leaves the previous report visible under **Previous evaluation** until the next valid submission.

**Failure behavior.** The web app uses live AI only. The first attempt uses a 4-second connection timeout and a 20-second read timeout per operation. If an empty, truncated or malformed report or a rejected explanation arrives within 12 seconds, the server requests one corrected AI report with a 10-second read timeout. Rate limits, timeouts and invalid citations do not trigger that retry. A provider error, rejected evidence or invalid explanation produces an error without a score. The CLI has a separate offline mode and can retry eligible live failures twice.

## How scoring works

**Groundedness (%) = supported claims ÷ all extracted answer claims × 100**

Each claim counts once, including repetitions. The number of policy rules and facts mentioned in the explanation do not affect the denominator. The report includes both `groundedness` (0–1) and `groundedness_percent` (0–100).

| Claim verdict | Interpretation |
| --- | --- |
| `SUPPORTED` | A policy statement supports the claim under the stated conditions. |
| `CONTRADICTED` | A policy statement conflicts with the claim. |
| `UNSUPPORTED` | The evidence is insufficient or ambiguous. |
| `OFF_TOPIC` | The claim is unrelated to the policy. |

The overall verdict is **Fully Supported** when all claims have support and **Partially Supported** when only some do. With no supported claims, a contradiction takes priority. Otherwise, an entirely unrelated answer is **Off Topic** and the remaining cases are **Unsupported**.

Groundedness measures support for what the answer says. It does not measure relevance to the customer's question or completeness. The CLI and Python interface can check explicitly required facts separately.

## Policy and test cases

The [four built-in rules](data/policies/returns.txt) cover return eligibility, postage, refund timing and engraved lamps. **Reference Policy** shows plain-language summaries and the exact wording used as evidence. Users can add or delete their own browser-stored rules, up to 20 single-line rules of 500 characters each. Manual checks append these rules to the built-in policy.

**Test Cases** uses the original policy and three [labeled fixtures](data/examples/cases.json). The server compares the actual ordered claim verdicts and percentage with the expected values. A provider error is separate from a failed comparison.

| Fixture | Expected claim verdicts | Expected score |
| --- | --- | ---: |
| `supported` | SUPPORTED | 100% |
| `unsupported` | UNSUPPORTED | 0% |
| `mixed` | SUPPORTED, UNSUPPORTED | 50% |

The offline demo also covers conflicting durations, an unrelated claim, negation and an omitted fact. There are [12 additional answer files](data/answers) for manual testing.

## Run locally

### Web app

Use Python 3.11+, uv, Node.js 22.12+ and npm. Run all commands from the repository root.

1. Copy [`.env.example`](.env.example) to `.env` if the file does not already exist. Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` on the server. Environment variables take priority over the file.
2. The [Render configuration](render.yaml) selects `z-ai/glm-5.3:free`. Other models need a route supporting [structured output](https://openrouter.ai/docs/guides/features/structured-outputs) and [zero data retention](https://openrouter.ai/docs/guides/features/zdr).
3. Build the frontend and start the service.

```sh
npm --prefix frontend ci
npm --prefix frontend run build
uv run --locked --extra web uvicorn grounded_api.main:app --host 127.0.0.1 --port 8000
```

Open [Ground Check locally](http://127.0.0.1:8000). After building, only the last command is needed to restart. For frontend development, run `npm --prefix frontend run dev` in a second terminal. Vite proxies API calls to port 8000.

### CLI and Python

```sh
uv run --locked python -m grounded --reference data/policies/returns.txt --answer data/examples/mixed.txt
```

Append `--live` to use OpenRouter. Otherwise, the checker uses normalized text matching, a few contradiction rules and keyword overlap. Use `--question "…"` for a display label, `--verbose` for operational logs, and `--required FILE` for omissions. Each required fact must be a complete policy line. Missing facts do not reduce the score.

```python
from grounded import Request, check

request = Request(
    reference="Engraved lamps cannot be returned.",
    answer="Engraved lamps can be returned.",
)
report = check(request)
print(report.model_dump_json(indent=2))
```

For live Python evaluation, import `OpenRouter` from `grounded` and pass `OpenRouter.configured()` as the second argument to `check`.

## HTTP API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check whether AI credentials are configured. This makes no model call. |
| GET | `/api/policy` | Read the original rules and plain-language summaries. |
| GET | `/api/test-cases` | List the three web fixtures and expected results. |
| POST | `/api/evaluate` | Evaluate a question and answer with optional `additions`. |
| POST | `/api/test-cases/{name}/run` | Run a fixture and return the report with `passed`. Send `{}` as JSON. |

```sh
curl -sS http://127.0.0.1:8000/api/evaluate \
  -H 'Content-Type: application/json' \
  -d '{"question":"Who pays return postage?","answer":"The customer pays return postage."}'
```

See the [API routes](src/grounded_api/main.py), [web input schema](src/grounded_api/schemas.py) and [report schema](src/grounded/models.py). Invalid inputs return HTTP 422. The hosted quota returns 429 when exhausted. Failed model verification returns 502.

## Verification

```sh
uv run --locked --extra web pytest -q
uv run --locked --extra web ruff check
uv run --locked --extra web ruff format --check
npm --prefix frontend test
```

The default suites use simulated provider responses. For a live model smoke test, run `RUN_LIVE=1 uv run --locked --extra web pytest -q tests/test_live.py`. With the local server running and Google Chrome installed, `node frontend/live-check.mjs` exercises a manual evaluation, all three fixtures and error handling.

## Deploy to Render

[Deploy from this repository](https://render.com/deploy?repo=https://github.com/MOHANK-07/ai-answer-groundedness-checker) using [render.yaml](render.yaml). Supply `OPENROUTER_API_KEY` as a private environment variable. Check `/api/health` and run a test case after deployment.

The public demo has no sign-in. Visitors share 10 JSON API submissions per minute per server process and the model provider's quota. Use fictional examples and a restricted API key. Keep keys out of the frontend and Git. The first request after the free service sleeps may take longer.

## Limitations and next improvement

The splitter can misread compound sentences or exceptions. Numeric checks can reject valid paraphrases, and a real quotation can still be irrelevant. Treat the model's explanation as a summary to check against the evidence.

The next improvement would be a labeled set of near-identical answers that change just one condition, such as *unused* to *used*. Measuring how often those changes receive false support would show where to improve verification.
