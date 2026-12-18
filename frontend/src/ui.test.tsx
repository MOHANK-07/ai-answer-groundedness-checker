// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Evaluator } from "./Evaluator";
import { TestCases } from "./TestCases";
import { Results } from "./Results";
const item = {
  name: "supported",
  title: "Fully Supported",
  question: "Who pays?",
  answer: "The customer pays return postage.",
  expected: ["SUPPORTED" as const],
  expected_percent: 100,
};
const report = {
  mode: "offline",
  groundedness_percent: 0,
  overall: "Unsupported",
  score_explanation: "No supporting rule.",
  missing_facts: ["A required fact."],
  claims: [
    { claim: "Example claim", verdict: "UNSUPPORTED" as const, evidence: null },
  ],
};
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
it("prevents empty input, loads a fixture and sends only two fields", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json(report));
  vi.stubGlobal("fetch", fetch);
  render(<Evaluator cases={[item]} live={false} />);
  const submit = screen.getByText("Evaluate");
  fireEvent.click(submit);
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("Load example"), {
    target: { value: item.name },
  });
  fireEvent.click(submit);
  await screen.findByText("No supporting rule.");
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({
    question: item.question,
    answer: item.answer,
  });
  fireEvent.click(screen.getByText("Clear"));
  expect(screen.queryByText("No supporting rule.")).toBeNull();
});
it("recovers from a provider error", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json({ detail: "Retry later." }, { status: 502 }),
      ),
  );
  render(<TestCases cases={[item]} />);
  fireEvent.click(screen.getByText("Run Test"));
  expect((screen.getByRole("button") as HTMLButtonElement).disabled).toBe(true);
  await screen.findByText("Retry later.");
  expect((screen.getByRole("button") as HTMLButtonElement).disabled).toBe(
    false,
  );
});
it("shows failures returned by the API", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(Response.json({ ...report, passed: false })),
  );
  render(<TestCases cases={[item]} />);
  fireEvent.click(screen.getByText("Run Test"));
  await screen.findByText("Fail");
});
it("distinguishes missing evidence from missing facts", () => {
  render(<Results result={report} />);
  expect(screen.getByText("A required fact.")).toBeTruthy();
  expect(screen.getByText(/No supporting evidence/)).toBeTruthy();
});

it("identifies the fallback and keeps the submitted text", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      Response.json({
        ...report,
        notice: "The model’s citations did not pass verification.",
      }),
    )
    .mockResolvedValueOnce(Response.json(report));
  vi.stubGlobal("fetch", fetch);
  render(<Evaluator cases={[item]} live />);
  fireEvent.change(screen.getByLabelText("Load example"), {
    target: { value: item.name },
  });
  fireEvent.click(screen.getByText("Evaluate"));
  await screen.findByText("Local result");
  expect(screen.getByDisplayValue(item.answer)).toBeTruthy();
  fireEvent.click(screen.getByLabelText("Instant local check"));
  fireEvent.click(screen.getByText("Evaluate"));
  expect(JSON.parse(fetch.mock.calls[1][1].body).local).toBe(true);
  await screen.findByText(report.score_explanation);
  expect(screen.queryByText("Local result")).toBeNull();
});
