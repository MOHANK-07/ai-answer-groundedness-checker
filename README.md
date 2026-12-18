# GroundCheck

Check each statement in a support answer against a policy. The CLI prints JSON with the original claims, verdicts, policy excerpts, a score from 0 to 1, and any missing required facts. The same Python function can serve a future UI.

## Run the web app

Use Python 3.11+, uv, Node.js 22.12+ and npm. Run these commands from the repository root.

```sh
npm --prefix frontend ci
npm --prefix frontend run build
uv run --locked --extra web uvicorn grounded_api.main:app --host 127.0.0.1 --port 8000
```

Open [GroundCheck](http://127.0.0.1:8000). After the initial build, only the last command is needed. For frontend development, keep the API running and execute `npm --prefix frontend run dev` in another terminal. Vite proxies API calls to port 8000. Rebuild and restart after changing the production bundle.

- **Evaluator** accepts a question and answer or loads an example. The question provides context only. The server reads all four rules from `data/policies/returns.txt` and passes the answer and policy to the existing checker. Expand a claim to inspect its evidence. Required facts appear only when supplied to the checker.
- **Test Cases** runs the supported, unsupported and mixed fixtures from `data/examples/cases.json`. Questions are display metadata added by the adapter. Pass requires matching ordered verdicts and percentage. An API error is separate from a failed comparison.
- **Reference Policy** displays four locked rules in plain English with their original evidence wording available. Add up to 20 single-line rules of 500 characters each. They stay in this browser’s local storage and are included in manual evaluations, including live model requests. Do not add confidential information. Use the trash button to remove your own rules. Changing rules clears the previous evaluation. The three built-in tests always use the original policy.
- **Architecture** walks through the six stages of evaluation and shows where the model and Python are used.

Groundedness is supported answer claims divided by all answer claims, multiplied by 100. The number of policy rules does not enter the calculation. For example, one supported claim out of four earns 25%. The splitter recognizes common independent clauses even when joined with a comma. Complex phrasing can still be ambiguous. The model is instructed to give earlier policy rules priority, but semantic conflicts between custom and built-in rules may be missed. Avoid adding conflicting rules.

The web app requires OpenRouter credentials and a model in the project root. Manual evaluations and built-in tests use AI only. The server validates the model’s citations and explanation before scoring. A failed model request returns an error without a score. Live requests may incur charges. The CLI still offers its separate offline demo. For local use, keep the server on loopback. The public demo has no authentication. Never place API keys in the frontend.

FastAPI exposes GET endpoints at `/api/health`, `/api/policy`, and `/api/test-cases`. POST a JSON object with `question`, `answer` and an optional `additions` array of custom rules to `/api/evaluate` or run a sample with POST `/api/test-cases/{name}/run`. The adapter adds an overall label from the claim verdicts. If some claims are supported, the answer is partially supported. When none are supported, contradictions take precedence over insufficient evidence. The checker supplies all scores and explanations.

Run component tests with `npm --prefix frontend test`. With the app running in live mode and Google Chrome installed, `node frontend/live-check.mjs` exercises a manual example, all three cases, and error handling. It sends fictional examples to OpenRouter. Use `uv run --locked --extra web pytest -q` for Python tests while developing the app.

## Deploy the web app and agent to Render

[Deploy to Render](https://render.com/deploy?repo=https://github.com/MOHANK-07/ai-answer-groundedness-checker)

The Blueprint builds React and runs FastAPI and the LangGraph checker together on one free web service. Set `OPENROUTER_API_KEY` in Render's secret field. The Blueprint pins a free model. Use a dedicated restricted key. Never paste it into the repository. Verify `/api/health` and run a live example after deployment.

Public visitors share a limit of 10 API submissions per minute per instance and can consume the free model quota. Free instances sleep after inactivity, so the first request can be slow. Use fictional examples. The hosted server receives the question, answer and additional rules. Only the answer claims and policy go to OpenRouter.

## Run the seven examples

From the repository root, with [uv](https://docs.astral.sh/uv/) and Python 3.11 or later, run

```sh
uv run --locked python -m grounded --demo
```

The first run downloads dependencies. The demo uses fictional data and makes no model calls. To check your own UTF-8 text files, replace the paths below.

```sh
uv run --locked python -m grounded --reference data/policies/returns.txt --answer data/examples/mixed.txt
```

| Claim | Verdict | Evidence |
| --- | --- | --- |
| Refunds take 7 business days. | SUPPORTED | Refunds take 7 business days. |
| Lamp returns earn store credit. | UNSUPPORTED | None |

One of two claims has support, so the score is 0.5. Each claim counts once, including repetitions. Unsupported means evidence is insufficient. Contradicted means the policy directly conflicts with the claim. Off-topic means the subject appears unrelated.

Pass `--required FILE` to check omissions. Copy one complete policy line per row, with a single fact per line. Only supported claims matching the required text after normalization count. Missing facts do not lower groundedness. The checker cannot infer what the customer needed without a question.

## Python interface

```python
from grounded import Request, check

request = Request(
    reference="Engraved lamps cannot be returned.",
    answer="Engraved lamps can be returned.",
)
report = check(request)
print(report.model_dump_json(indent=2))
```

## Optional OpenRouter mode

1. Copy `.env.example` to `.env` if needed. Keep the file private. Alternatively set environment variables directly.
2. Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` to your key and an exact model ID. Environment variables take priority. Choose a route supporting [structured output](https://openrouter.ai/docs/guides/features/structured-outputs) and [zero data retention](https://openrouter.ai/docs/guides/features/zdr). Some routes may be unavailable with these restrictions.
3. Append `--live` to the file command. In Python pass `OpenRouter.configured()` from `grounded` as the second argument to `check`.

Live mode sends the policy and answer to OpenRouter and a downstream model provider. Use authorized, redacted text only. Charges may apply. Use a restricted key with a spending limit. Keep private inputs under the ignored `private/` directory. Treat JSON reports as sensitive because they contain answer and policy excerpts.

## How it works

1. Pydantic rejects missing, blank, mistyped and oversized inputs. Limits are 20,000 reference characters, 4,000 answer characters, 300 policy statements, 40 claims and 20 required facts of up to 500 characters each.
2. Python splits sentences and separates some clauses. Keeping the original text makes it possible to detect omitted or reordered claim IDs.
3. Offline mode compares normalized statements, checks simple can/cannot reversals and fixed refund durations, then uses word overlap to distinguish unsupported from off-topic. Live mode asks one model to judge the full batch. Untrusted text goes into a separate JSON user message. The model has no tools.
4. Pydantic validates the returned schema. Python checks ordered IDs, citation bounds, word overlap, simple negations and numeric consistency. Evidence comes from the policy by index. The model cannot supply a fabricated quote or a score.
5. In the CLI, LangGraph routes invalid responses and transient failures back to verification for up to two retries. Connection timeout is 4 seconds and read timeout is 30 seconds per operation. A long Retry-After ends the run. Failed verification yields no score. Python computes the final report only after validation.

Use `--verbose` for operational counts and retry categories on stderr. The application does not log text, credentials or provider response bodies. Tracing is disabled during graph execution. Exit codes are 0 for success, 2 for argument, file or input validation errors and 1 for evaluation or configuration failures.

## Verify

```sh
uv run --locked pytest -q
uv run --locked ruff check
uv run --locked ruff format --check
```

Tests exercise the seven labeled examples, invalid inputs, evidence checks, prompt separation, secret redaction, provider failures and retry limits. The default suite uses a mock HTTP transport. To run the optional live smoke test with a fictional policy and configured credentials, use `RUN_LIVE=1 uv run --locked pytest -q tests/test_live.py`.

## Limitations and next change

Use short English statements. Compound claims and exceptions can be split incorrectly. Offline matching misses paraphrases and many contradictions. A valid citation can still be irrelevant or omit an eligibility condition. Negation and number guards can reject valid paraphrases. Prompt separation reduces injection risk but cannot guarantee correct reasoning. Review consequential decisions manually.

Next I would label examples that change one condition at a time, then compare false support rates for the two modes. A claim that extends a premium-only benefit to all customers would be a priority case.

## Show a question and percentage

Choose a file from [12 sample answers](data/answers). The question is a display label only. It stays local and does not affect scoring.

```sh
uv run --locked python -m grounded --reference data/policies/returns.txt --answer data/answers/12_combined.txt --question "Who pays return postage, how long do refunds take, and do I get store credit?"
```

Append `--live` to verify with OpenRouter. The percentage counts supported claims out of all evaluated claims. It does not measure how completely the answer addresses the question.

## Why the answer earned its score

Each report ends with `groundedness_percent` and `score_explanation`. Python computes the supported fraction. In live mode the model explains the verdicts in the same request. Explanations are commentary and can contain errors. Check the cited policy excerpts. Offline mode uses a claim-by-claim summary, which also serves as a fallback for blank or overly long explanations, explicit score language or unfamiliar numbers.
