import { useState, useEffect } from "react";
import {
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  CircleX,
  Ban,
  TriangleAlert,
  LoaderCircle,
} from "lucide-react";
import type { Report } from "./api";
const labels = {
  SUPPORTED: ["Supported", CheckCircle2, "green"],
  CONTRADICTED: ["Contradicted", CircleX, "red"],
  UNSUPPORTED: ["Unsupported", CircleHelp, "amber"],
  OFF_TOPIC: ["Off topic", Ban, "neutral"],
} as const;

export function Pending() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <span className="inline-flex items-center gap-2">
      <LoaderCircle size={18} className="animate-spin" /> Evaluating…{" "}
      {seconds > 0 && seconds + "s"}
    </span>
  );
}
export function Results({ result: r }: { result: Report }) {
  const tone =
    r.overall === "Fully Supported"
      ? "green"
      : r.overall === "Contradicted"
        ? "red"
        : r.overall === "Off Topic"
          ? "neutral"
          : "amber";
  return (
    <div className="results">
      {r.notice && (
        <div className="fallback" role="status">
          <strong>Local result</strong> · {r.notice} Local rules can miss
          paraphrases. Try Evaluate again for a live check.
        </div>
      )}
      <div className="flex items-center gap-5">
        <div className={"gauge " + tone}>
          <svg viewBox="0 0 100 100" aria-hidden>
            <circle cx="50" cy="50" r="44" stroke="var(--line)" />
            <circle
              cx="50"
              cy="50"
              r="44"
              pathLength="100"
              stroke="currentColor"
              strokeDasharray={r.groundedness_percent + " 100"}
            />
          </svg>
          <b>{r.groundedness_percent}%</b>
        </div>
        <div>
          <h3>Groundedness score</h3>
          <span className={"badge " + tone}>{r.overall}</span>
        </div>
      </div>
      <h3 className="mt-5">Why this score?</h3>
      <p>{r.score_explanation}</p>
      <h3 className="mt-6 mb-3">Claim breakdown ({r.claims.length})</h3>
      {r.claims.map((c, i) => {
        const [name, Icon, color] = labels[c.verdict];
        return (
          <details key={i} open={c.verdict === "CONTRADICTED"}>
            <summary>
              <Icon size={18} className={color} />
              <span>{c.claim}</span>
              <span className={"badge " + color}>{name}</span>
              <ChevronDown size={16} />
            </summary>
            <p>
              {c.evidence ? (
                <>
                  <strong>Policy evidence</strong>
                  <br />“{c.evidence}”
                </>
              ) : c.verdict === "OFF_TOPIC" ? (
                "This claim falls outside the reference policy."
              ) : (
                "No supporting evidence was found in the policy."
              )}
            </p>
          </details>
        );
      })}
      {r.missing_facts.length > 0 && (
        <>
          <h3 className="mt-5">Missing required facts</h3>
          {r.missing_facts.map((f) => (
            <p key={f}>{f}</p>
          ))}
        </>
      )}
    </div>
  );
}
export function ErrorMessage({ text }: { text: string }) {
  return (
    <div className="error" role="alert">
      <TriangleAlert size={18} />
      {text}
    </div>
  );
}
