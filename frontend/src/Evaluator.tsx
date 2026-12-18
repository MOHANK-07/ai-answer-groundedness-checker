import { useState, type FormEvent } from "react";
import { ChartNoAxesColumn, TextCursorInput, FileSearch } from "lucide-react";
import { api, type Example, type Report } from "./api";
import { ErrorMessage, Pending, Results } from "./Results";

export function Evaluator({
  cases,
  live,
  custom,
}: {
  cases: Example[];
  live: boolean;
  custom?: string[];
}) {
  const [question, ask] = useState("");
  const [answer, write] = useState("");
  const [record, set] = useState<{
    report: Report;
    rules?: string[];
    question: string;
    answer: string;
  }>();
  const result = record?.report;
  const changed =
    record &&
    (record.question !== question ||
      record.answer !== answer ||
      record.rules !== custom);
  const [error, fail] = useState("");

  const [busy, wait] = useState(false);
  function update(q: string, a: string) {
    ask(q);
    write(a);
    fail("");
  }
  async function evaluate(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    if (!question.trim() || !answer.trim()) {
      fail("Enter both the user question and AI answer.");
      return;
    }
    if ([...question].length > 2000 || [...answer].length > 4000) {
      fail("Shorten the input to fit the character limits.");
      return;
    }
    wait(true);
    set(undefined);
    fail("");
    try {
      set({
        report: await api<Report>("evaluate", {
          question,
          answer,

          additions: custom?.length ? custom : undefined,
        }),
        question,
        answer,
        rules: custom,
      });
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="grid items-start gap-6 lg:grid-cols-2">
      <form className="panel" onSubmit={evaluate}>
        <div className="panelTitle">
          <TextCursorInput />
          <h2>Evaluation input</h2>
          <div className="pick ml-auto">
            Load example
            <select
              aria-label="Load example"
              value=""
              disabled={busy}
              onChange={(e) => {
                const c = cases.find((x) => x.name === e.target.value);
                if (c) update(c.question, c.answer);
              }}
            >
              <option value="" disabled>
                Load example
              </option>
              {cases.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.title}
                </option>
              ))}
            </select>
          </div>
        </div>
        <fieldset disabled={busy} className="pad">
          <label htmlFor="question">
            User Question <small>{[...question].length} / 2,000</small>
          </label>
          <textarea
            id="question"
            rows={3}
            value={question}
            onChange={(e) => update(e.target.value, answer)}
            placeholder="Enter the original question asked by the user…"
          />
          <label htmlFor="answer">
            AI Answer <small>{[...answer].length} / 4,000</small>
          </label>
          <textarea
            id="answer"
            rows={6}
            value={answer}
            onChange={(e) => update(question, e.target.value)}
            placeholder="Paste the AI-generated answer here…"
          />
          {error && <ErrorMessage text={error} />}
          <div className="actions">
            <button
              type="button"
              className="secondary"
              onClick={() => update("", "")}
            >
              Clear
            </button>
            <button className="primary flex-1" disabled={!live}>
              {busy ? <Pending /> : <>Evaluate</>}
            </button>
          </div>
        </fieldset>
      </form>
      <section className="panel output" aria-live="polite">
        <div className="panelTitle">
          <ChartNoAxesColumn />
          <h2>Evaluation results</h2>
          <small className="ml-auto">
            {busy
              ? "Verifying…"
              : changed
                ? "Previous evaluation"
                : result
                  ? "Verified by AI"
                  : ""}
          </small>
        </div>
        {result ? (
          <div className="pad">
            {changed && (
              <p role="status" className="mb-4 text-sm">
                This score is from your previous submission. Select Evaluate to
                check your changes.
              </p>
            )}
            <Results result={result} />
          </div>
        ) : (
          <div className="empty">
            <div className="documentIcon">
              <FileSearch size={38} strokeWidth={1.5} />
            </div>
            <h3>
              {busy
                ? "Checking claims…"
                : error
                  ? "No score issued"
                  : "Ready to evaluate"}
            </h3>
            <p>
              {busy
                ? "Comparing the answer with the reference policy."
                : error
                  ? "Review the message beside your inputs and try again."
                  : "Enter a question and an AI answer to see the groundedness score and claim breakdown."}
            </p>
          </div>
        )}
      </section>
      <div className="lg:col-span-2">
        <p className="note">
          {live
            ? "OpenRouter evaluates the answer against the policy. The question is for context only."
            : "AI verification requires an OpenRouter model and API key."}{" "}
          {custom?.length
            ? "Includes " + custom.length + " of your rules."
            : ""}{" "}
        </p>
      </div>
    </div>
  );
}
