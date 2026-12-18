import { chromium } from "playwright-core";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const p = await browser.newPage({ viewport: { width: 1350, height: 910 } });
  p.setDefaultTimeout(120000);
  p.on("pageerror", (e) => console.log("pageerror", e.message));
  await p.goto("http://127.0.0.1:8000/");
  await p.getByText("Ready to evaluate").waitFor();
  await p.evaluate(() => document.fonts.ready);
  await p.setViewportSize({ width: 390, height: 844 });
  assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth));
  await p.setViewportSize({ width: 1350, height: 910 });
  const submit = p.locator(".actions .primary");
  await submit.click();
  await p.getByRole("alert").waitFor();
  await p
    .locator("#question")
    .fill("Who pays return postage and how long do refunds take?");
  await p
    .locator("#answer")
    .fill("The customer pays return postage. Refunds take 2 business days.");
  async function check(button, path, section) {
    const pending = p.waitForResponse((r) => r.url().endsWith(path));
    await button.click();
    assert(await button.isDisabled());
    const r = await pending;
    const data = await r.json();
    console.log(
      path,
      r.status(),
      data.mode,
      data.groundedness_percent,
      data.passed,
      data.detail,
    );
    assert(r.ok, data.detail);
    assert.equal(data.mode, "live");
    await section.locator(".results").waitFor();
    const text = await section.textContent();
    for (const part of [
      data.groundedness_percent + "%",
      data.overall,
      data.score_explanation,
      ...data.claims.flatMap((c) => [c.claim, c.evidence].filter(Boolean)),
    ])
      assert(text.includes(part), part);
    if (data.passed !== undefined)
      assert.equal(
        await section.locator("[role=status]").textContent(),
        data.passed ? "Pass" : "Fail",
      );
    if (data.passed !== undefined) assert(data.passed);
  }
  await check(submit, "/api/evaluate", p.locator(".output"));
  await p.getByRole("link", { name: "Test Cases" }).click();
  for (const [i, id] of ["supported", "unsupported", "mixed"].entries()) {
    const section = p.locator("article").nth(i);
    await check(
      section.getByRole("button"),
      "/api/test-cases/" + id + "/run",
      section,
    );
  }
  await p.getByRole("link", { name: "Reference Policy" }).click();
  assert.equal(await p.locator("li").count(), 4);
  await p.getByRole("link", { name: "Evaluator" }).click();
  await p.route("**/api/evaluate", (route) =>
    route.fulfill({
      status: 502,
      json: {
        detail:
          "The evaluator could not verify this answer. Try again shortly.",
      },
    }),
  );
  await submit.click();
  await p.getByRole("alert").waitFor();
  assert(await submit.isEnabled());
  console.log("error state ok");
} finally {
  await browser.close();
}
