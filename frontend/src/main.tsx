import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ScanLine,
  FlaskConical,
  BookOpen,
  Moon,
  Sun,
  ArrowUpRight,
  ScrollText,
} from "lucide-react";
import { api, type Example } from "./api";
import { Evaluator } from "./Evaluator";
import { TestCases } from "./TestCases";
import { ErrorMessage } from "./Results";
import "@fontsource-variable/inter/index.css";
import "./style.css";

const tabs = [
  {
    hash: "evaluator",
    name: "Evaluator",
    icon: ScanLine,
    title: "Answer evaluator",
    sub: "Check how well an AI answer is supported by the reference policy.",
  },
  {
    hash: "tests",
    name: "Test Cases",
    icon: FlaskConical,
    title: "Test Cases",
    sub: "Run the checker on sample answers and compare the results with the expected verdicts.",
  },
  {
    hash: "policy",
    name: "Reference Policy",
    icon: BookOpen,
    title: "Reference Policy",
    sub: "These rules are the source of truth for every evaluation.",
  },
];
function current() {
  return tabs.find((t) => t.hash === location.hash.slice(1)) || tabs[0];
}
function App() {
  const [tab, open] = useState(current);
  const [dark, toggle] = useState(() => localStorage.theme === "dark");
  const [data, load] = useState<{
    mode: string;
    rules: string[];
    cases: Example[];
  }>();
  const [error, fail] = useState("");
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    const route = () => {
      open(current());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", route);
    Promise.all([
      api<{ mode: string }>("health"),
      api<{ rules: string[] }>("policy"),
      api<Example[]>("test-cases"),
    ])
      .then(([h, p, cases]) => load({ ...h, ...p, cases }))
      .catch((e) => fail(e.message));
    return () => window.removeEventListener("hashchange", route);
  }, []);
  return (
    <>
      <header>
        <div className="wrap bar">
          <a className="brand" href="#evaluator">
            <img width="36" height="36" src="/mark.svg" alt="" />
            GroundCheck
          </a>
          <nav>
            {tabs.map((t) => (
              <a
                key={t.hash}
                aria-current={t === tab ? "page" : undefined}
                href={"#" + t.hash}
              >
                <t.icon size={17} />
                {t.name}
              </a>
            ))}
          </nav>
          <div className="tools">
            <span className={"mode " + data?.mode}>
              {data
                ? data.mode === "live"
                  ? "Live mode"
                  : "Offline mode"
                : error
                  ? "Unavailable"
                  : "Connecting"}
            </span>
            <button
              aria-label={dark ? "Use light theme" : "Use dark theme"}
              onClick={() => toggle(!dark)}
            >
              {dark ? <Sun size={19} /> : <Moon size={19} />}
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="intro">
          <div>
            <h1>{tab.title}</h1>
            <p>{tab.sub}</p>
          </div>
          {tab !== tabs[2] && (
            <a href="#policy" className="policyLink">
              <BookOpen size={17} />
              Lamp returns policy
              <ArrowUpRight size={15} />
            </a>
          )}
        </div>
        {error ? (
          <>
            <ErrorMessage text={error} />
            <button
              className="secondary mt-4"
              onClick={() => location.reload()}
            >
              Retry
            </button>
          </>
        ) : data ? (
          <>
            <div hidden={tab !== tabs[0]}>
              <Evaluator live={data.mode === "live"} cases={data.cases} />
            </div>
            <div hidden={tab !== tabs[1]}>
              <TestCases cases={data.cases} />
            </div>
            <section hidden={tab !== tabs[2]} className="panel">
              <div className="panelTitle">
                <ScrollText />
                <h2>Lamp returns policy</h2>
                <small className="ml-auto">{data.rules.length} rules</small>
              </div>
              <ol>
                {data.rules.map((rule, i) => (
                  <li key={i}>
                    <span className="number">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    {rule}
                  </li>
                ))}
              </ol>
            </section>
          </>
        ) : (
          <p role="status">Loading GroundCheck…</p>
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
