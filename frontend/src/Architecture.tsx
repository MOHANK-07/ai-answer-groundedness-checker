import { useState } from "react";
import {
  MessagesSquare,
  FileCheck2,
  Split,
  BrainCircuit,
  ShieldCheck,
  ChartPie,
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
export function Architecture() {
  const [active, choose] = useState(0);
  const steps = [
    {
      icon: MessagesSquare,
      title: "Enter an answer",
      tool: "React",
      text: "Enter the customer’s question and the AI answer. Only the answer is scored. The question is sent to Ground Check for context and stays out of the model request.",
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
      tool: "OpenRouter · AI",
      text: "The model checks the claims against the policy and returns verdicts, evidence IDs and an explanation.",
    },
    {
      icon: ShieldCheck,
      title: "Verify evidence",
      tool: "LangGraph · Pydantic",
      text: "The checker validates each decision, looks up original policy quotes and checks numbers and negation. If verification fails, the app shows an error and withholds the score.",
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
            {active === 5 ? "Start over" : "Next step"}
          </button>
        </div>
      </section>
      <Formula />
    </div>
  );
}
