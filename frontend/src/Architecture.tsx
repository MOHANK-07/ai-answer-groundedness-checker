import { useState } from "react";
import {
  MessagesSquare,
  FileCheck2,
  Split,
  BrainCircuit,
  ShieldCheck,
  ChartPie,
  ArrowRight,
  ArrowDown,
} from "lucide-react";
export function Formula() {
  return (
    <div className="panel pad formula">
      <h2>How groundedness is calculated</h2>
      <div className="equation">
        <strong>Score</strong> = <span>Supported claims</span> ÷{" "}
        <span>All answer claims</span> × 100
      </div>
      <p>
        One supported claim out of four earns <b>25%</b>. Two incorrect refund
        times earn <b>0%</b> (0 of 2). Policy rules and facts in the explanation
        never count as answer claims.
      </p>
    </div>
  );
}
export function Architecture({ live }: { live: boolean }) {
  const [active, choose] = useState(0);
  const steps = [
    {
      icon: MessagesSquare,
      title: "Enter an answer",
      tool: "React",
      text: "Enter the customer’s question and the AI answer. Only the answer is scored. The question stays on the local server and browser.",
    },
    {
      icon: FileCheck2,
      title: "Load the policy",
      tool: "FastAPI · Pydantic",
      text: "The server validates your inputs and reads the four locked rules. Manual evaluations also use your saved rules. Test cases use the original policy.",
    },
    {
      icon: Split,
      title: "Separate claims",
      tool: "Python",
      text: "Python separates sentences and some independent clauses. For example, “You pay return postage. Refunds take 2 business days.” becomes two claims.",
    },
    {
      icon: BrainCircuit,
      title: "Check each claim",
      tool: live ? "OpenRouter · Live" : "Python · Offline",
      text: live
        ? "LangGraph sends the claims and policy to the configured model. It returns a verdict for each claim, evidence IDs and a short explanation."
        : "Local rules compare wording, refund durations and negation. They can miss paraphrases. No model request is sent.",
    },
    {
      icon: ShieldCheck,
      title: "Verify evidence",
      tool: "LangGraph · Pydantic",
      text: "The checker validates each decision, looks up original policy quotes and checks numbers and negation. A failed live check triggers a separate, labeled local evaluation. Built-in tests report live errors directly.",
    },
    {
      icon: ChartPie,
      title: "Show the score",
      tool: "Python · React",
      text: "Python counts supported claims and calculates a percentage. The app displays the score, the explanation and expandable evidence. In the example, only return postage matches, so the score is 50%.",
    },
  ];
  const step = steps[active];
  return (
    <div className="grid gap-5">
      <section className="panel pad">
        <h2>From answer to evidence</h2>
        <p className="mt-1">Select a step to see what happens.</p>
        <div className="flow">
          {steps.map(({ icon: Icon, title }, i) => (
            <div key={title}>
              <button aria-pressed={i === active} onClick={() => choose(i)}>
                <Icon size={23} />
                <small>STEP {i + 1}</small>
                {title}
              </button>
              {i < steps.length - 1 && (
                <>
                  <ArrowRight className="across" size={15} />
                  <ArrowDown className="down" size={15} />
                </>
              )}
            </div>
          ))}
        </div>
        <div className="focusStep" aria-live="polite">
          <span className="badge">{step.tool}</span>
          <h2 className="my-2">
            {active + 1}. {step.title}
          </h2>
          <p>{step.text}</p>
          <button
            className="mt-4"
            onClick={() => choose((active + 1) % steps.length)}
          >
            {active === 5 ? "Start over" : "Next step"} <ArrowRight size={16} />
          </button>
        </div>
      </section>
      <Formula />
    </div>
  );
}
