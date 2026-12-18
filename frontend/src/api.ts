export type Verdict =
  "SUPPORTED" | "UNSUPPORTED" | "CONTRADICTED" | "OFF_TOPIC";
export type Report = {
  groundedness_percent: number;
  overall: string;
  score_explanation: string;
  claims: { claim: string; verdict: Verdict; evidence: string | null }[];
  missing_facts: string[];
  mode: string;
  notice?: string;
};
export type Example = {
  name: string;
  title: string;
  question: string;
  answer: string;
  expected: Verdict[];
  expected_percent: number;
};
export type Run = Report & { passed: boolean };
export async function api<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(
      "/api/" + path,
      body === undefined
        ? {}
        : {
            method: "POST",
            signal: AbortSignal.timeout(26000),
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          },
    );
  } catch (e) {
    if (e instanceof DOMException && e.name === "TimeoutError")
      throw new Error(
        "This request took too long. Try the instant local check or retry later.",
      );
    throw new Error(
      "Cannot reach GroundCheck. Check the server and try again.",
    );
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data)
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : "The server did not return a result. Please retry.",
    );
  return data;
}
