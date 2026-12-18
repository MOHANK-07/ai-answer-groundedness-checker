import { Formula } from "./Architecture";
import { useState } from "react";
import { Play } from "lucide-react";
import { api, type Example, type Run } from "./api";
import { Results, Pending, ErrorMessage } from "./Results";
function Case({ item: c, index }: { item: Example; index: number }) {
  const [result, set] = useState<Run>();
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  async function run() {
    if (busy) return;
    wait(true);
    fail("");
    set(undefined);
    try {
      set(await api<Run>("test-cases/" + c.name + "/run", {}));
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <article className="panel case">
      <div className="panelTitle">
        <span className="number">0{index + 1}</span>
        <h2>{c.title}</h2>
        <button className="primary ml-auto" onClick={run} disabled={busy}>
          {busy ? (
            <Pending />
          ) : (
            <>
              <Play size={15} />
              Run Test
            </>
          )}
        </button>
      </div>
      <div className="pad">
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <h3>User Question</h3>
            <p>{c.question}</p>
          </div>
          <div>
            <h3>AI Answer</h3>
            <p>{c.answer}</p>
          </div>
        </div>
        <div className="comparison">
          <span>
            Expected{" "}
            <b>
              {c.title} · {c.expected_percent}%
            </b>
          </span>
          <span>
            Actual{" "}
            <b>
              {result
                ? result.overall + " · " + result.groundedness_percent + "%"
                : "—"}
            </b>
          </span>
          <span
            className={
              "badge " +
              (result ? (result.passed ? "green" : "red") : "neutral")
            }
            role="status"
          >
            {busy
              ? "Running"
              : error
                ? "Error"
                : result
                  ? result.passed
                    ? "Pass"
                    : "Fail"
                  : "Not run"}
          </span>
        </div>
        {error && <ErrorMessage text={error} />}
        {result && <Results result={result} />}
      </div>
    </article>
  );
}
export function TestCases({ cases }: { cases: Example[] }) {
  return (
    <div className="grid gap-5">
      <Formula />
      <p>These tests use the built-in policy only.</p>
      {cases.map((c, i) => (
        <Case key={c.name} item={c} index={i} />
      ))}
    </div>
  );
}
