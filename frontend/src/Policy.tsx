import { useState, type FormEvent } from "react";
import {
  LockKeyhole,
  Plus,
  Trash2,
  ArrowRight,
  NotebookPen,
} from "lucide-react";
import { ErrorMessage } from "./Results";

const key = "groundcheck.rules.v1";
export function readRules(): string[] {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || "[]");
    return Array.isArray(saved) && saved.every((r) => typeof r === "string")
      ? saved
      : [];
  } catch {
    return [];
  }
}
export function Policy({
  rules,
  plain,
  custom,
  change,
  live,
}: {
  rules: string[];
  plain: string[];
  custom: string[];
  change: (r: string[]) => void;
  live: boolean;
}) {
  const [draft, edit] = useState("");
  const [error, fail] = useState("");
  const [message, notify] = useState("");
  function save(next: string[], status: string) {
    try {
      localStorage.setItem(key, JSON.stringify(next));
    } catch {
      fail("Browser storage is unavailable. Enable it to save rules.");
      return;
    }
    change(next);
    notify(status);
    fail("");
    edit("");
  }
  function add(e: FormEvent) {
    e.preventDefault();
    const value = draft.trim();
    if (!/[\p{L}\p{N}]/u.test(value) || /[\p{C}\r\n]/u.test(value))
      return fail("Enter one readable rule on a single line.");
    if (custom.length >= 20)
      return fail("You can save up to 20 rules. Remove one to add another.");
    const clean = (s: string) =>
      s
        .toLowerCase()
        .replace(/[.!]+$/, "")
        .trim();
    if ([...rules, ...plain, ...custom].some((r) => clean(r) === clean(value)))
      return fail("This rule already exists.");
    save(
      [...custom, value],
      "Rule added. Evaluate an answer to see the updated score.",
    );
  }
  return (
    <div className="grid lg:grid-cols-2 items-start gap-6">
      <section className="panel">
        <div className="panelTitle">
          <LockKeyhole />
          <h2>Built-in rules</h2>
          <small className="ml-auto">Read only</small>
        </div>
        <ol>
          {plain.map((text, i) => (
            <li key={i}>
              <span className="number">0{i + 1}</span>
              {text}
            </li>
          ))}
        </ol>
        <div className="pad">
          <details>
            <summary className="block">
              View exact wording used as evidence
            </summary>
            {rules.map((r) => (
              <p key={r}>{r}</p>
            ))}
          </details>
        </div>
      </section>
      <section className="panel">
        <div className="panelTitle">
          <NotebookPen />
          <h2>Your rules</h2>
          <small className="ml-auto">{custom.length} / 20</small>
        </div>
        <form className="pad" onSubmit={add}>
          <label htmlFor="rule">
            Add a policy rule <small>{draft.length} / 500</small>
          </label>
          <textarea
            rows={3}
            id="rule"
            value={draft}
            maxLength={500}
            onChange={(e) => {
              edit(e.target.value);
              notify("");
              fail("");
            }}
            placeholder="Example: Returns require a purchase receipt."
          />
          <p className="mt-3 text-sm">
            Saved in this browser for manual evaluations. Built-in rules take
            priority.{" "}
            {live && "Live evaluations send these rules to OpenRouter."}
          </p>
          {error ? (
            <ErrorMessage text={error} />
          ) : (
            <p role="status" className="green mt-2 text-sm">
              {message}
            </p>
          )}
          <div className="flex gap-3 flex-wrap mt-4">
            <button className="primary">
              <Plus size={17} />
              Add rule
            </button>
            <a className="secondary flex items-center" href="#evaluator">
              Evaluate answer <ArrowRight size={16} />
            </a>
          </div>
        </form>
        <ol>
          {custom.map((r, i) => (
            <li className="border-t border-[var(--line)]" key={r}>
              <span className="break-all">{r}</span>
              <button
                className="ml-auto red p-2"
                aria-label={"Delete rule: " + r}
                onClick={() =>
                  save(
                    custom.filter((_, j) => i !== j),
                    "Rule removed.",
                  )
                }
              >
                <Trash2 size={18} />
              </button>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
