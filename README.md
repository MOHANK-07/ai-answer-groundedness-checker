# AI Answer Groundedness Checker

Check each statement in a support answer against a policy. The CLI prints JSON with the original claims, verdicts, policy excerpts, a score from 0 to 1, and any missing required facts. The same Python function can serve a future UI.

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
5. LangGraph routes invalid responses and transient failures back to verification for up to two retries. Connection timeout is 5 seconds and read timeout is 30 seconds per operation. A long Retry-After ends the run. Failed verification yields no score. Python computes the final report only after validation.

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

## Test the agent in LangSmith Studio

Create a private `.env` from `.env.example` if you do not already have one. From the repository root run

```sh
uv run --locked --group studio langgraph dev
```

Open [Studio](https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024), select **AI Answer Groundedness Checker** and start a fresh thread. Choose one of the 12 samples in [data/answers](data/answers), leave the answer blank, and submit. Try this input in JSON mode.

```json
{"sample":"12_combined","live":false}
```

Expect four claims and a score of 0.25. Switch `live` on to use OpenRouter. Paste your own answer to override the sample. The reference defaults to the lamp policy. Example 10 also checks for omitted postage information. Use a new thread for each independent test.

Studio runs on your machine and may store history locally. To save Studio traces in LangSmith, set `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` and `LANGSMITH_TRACING=true` in the private file, then restart the server. Traces include inputs and outputs even in offline evaluation mode. Use fictional data. Set tracing to false and restart to disable cloud logging. The standalone CLI still disables tracing.
