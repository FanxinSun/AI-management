// Offline regression tests. No Chrome, network, real answers or uploads.
import { test } from "node:test";
import assert from "node:assert/strict";
import vm from "node:vm";
import {
  checkSubmission, executeFill, matchFieldEntry, mergeFillSpec, pageKey, parseArgs, pickTargetTab,
} from "./chrome_ai_form.mjs";

const tabs = ["1234", "123"].map(id => ({ type: "page", id, url: "https://example.invalid/forms/" + id }));

test("URL prefixes, duplicate tabs and stale tab IDs", () => {
  assert.equal(pickTargetTab(tabs, { preferUrl: tabs[1].url }).tab.id, "123");
  assert.throws(() => pickTargetTab(tabs, { urlMatch: "forms/123" }), /Ambiguous/);
  assert.throws(() => pickTargetTab([...tabs, tabs[0]], { preferUrl: tabs[0].url }), /Ambiguous/);
  assert.throws(() => pickTargetTab(tabs, { targetId: "gone" }), /not found/);
});

test("field selectors, labels and type must agree", () => {
  const fields = ["Backup email", "Primary email"].map((label, idx) => ({ kind: "text", idx, label }));
  assert.throws(() => matchFieldEntry(fields, { match: "Email" }), /Ambiguous/);
  assert.equal(matchFieldEntry(fields, { match: "Primary email", idx: 0 }), null);
  assert.equal(matchFieldEntry(fields, { type: "file", idx: 1 }), null);
  assert.equal(matchFieldEntry(fields, { match: "Primary email" }).idx, 1);
});

test("native radio groups resolve the requested value exactly", () => {
  const fields = ["No restrictions","No"].map((radioValue, idx) =>
    ({ kind: "radio", name: "Choice", idx, radioValue }));
  assert.equal(matchFieldEntry(fields, { type: "radio", match: "Choice", option: "No" }).idx, 1);
  assert.equal(matchFieldEntry(fields, { type: "radio", match: "Choice", option: "N" }), null);
});

test("no default writer, spec-only submission, silent overwrite or Next plus Submit", () => {
  const target = ["fill", "--target-id", "123", "--page-key", "a".repeat(24)];
  assert.throws(() => parseArgs(["fill"]), /target/);
  assert.throws(() => parseArgs(["fill", "--target-id", "123", "--submit"]), /page-key/);
  const spec = obj => mergeFillSpec(parseArgs(target), Buffer.from(JSON.stringify(obj)).toString("base64"));
  assert.throws(() => spec({ submit: true }), /--submit/);
  assert.throws(() => spec({ fields: [{ overwrite: true }] }), /overwrite/);
  assert.throws(() => mergeFillSpec(parseArgs([...target, "--click-next", "--submit"])), /either/);
});

// Minimal DOM for the production inspection, edit and click expressions.
function fixture() {
  class Control {
    constructor(tag, attrs = {}) { this.tagName = tag; this.attrs = attrs; this.isConnected = true; }
    getAttribute(k) { return this.attrs[k] ?? null; }
    setAttribute(k, v) { this.attrs[k] = v; }
    removeAttribute(k) { delete this.attrs[k]; }
    getBoundingClientRect() { return { width: 80, height: 20 }; }
    get value() { return this.text || ""; }
    set value(value) { this.text = value; }
    closest() { return null; }
    focus() {}
    blur() {}
    scrollIntoView() {}
    dispatchEvent() {}
  }
  const city = new Control("INPUT", { "aria-label": "City" });
  const group = new Control("DIV", { "aria-label": "Options" });
  const radios = ["No restrictions", "No"].map(label => new Control("DIV", { "aria-label": label }));
  radios.forEach(r => { r.click = () => r.setAttribute("aria-checked", "true"); });
  group.querySelectorAll = () => radios;
  const button = new Control("BUTTON");
  button.innerText = "Submit";
  let clicks = 0;
  button.click = () => { clicks++; };
  const heading = new Control("H1");
  heading.innerText = "Step 1";
  const document = {
    body: { innerText: "Test form" }, title: "Demo", readyState: "complete", buttons: [button],
    querySelectorAll(q) {
      if (q.startsWith("input:not")) return [city];
      if (q.startsWith("button,")) return this.buttons;
      if (q.startsWith("h1,")) return [heading];
      if (q === '[role="radiogroup"]') return [group];
      if (q === "[data-cai-idx]") return [city, group];
      return [];
    },
    querySelector(q) {
      return [city, group].find(el => q === '[data-cai-idx="' + el.getAttribute("data-cai-idx") + '"]') || null;
    },
  };
  const window = { HTMLInputElement: Control, getComputedStyle: () => ({}) };
  const context = vm.createContext({ window, document, Event, CSS: { escape: String }, location: { href: tabs[0].url } });
  const client = { evalJS: async expr => JSON.parse(JSON.stringify(vm.runInContext(expr, context))) };
  const run = (fields, options = {}, key = "") =>
    executeFill(client, { timeoutMs: 50, pageKey: key }, { fields, preserveExisting: true, ...options });
  return { city, group, radios, heading, button, document, run, clicks: () => clicks };
}

const field = { match: "City", value: "Test city", type: "text" };
const radio = { match: "Options", option: "No", type: "radio" };

test("batch writes exact options and verifies live read-back", async () => {
  const f = fixture();
  const out = await f.run([field, radio]);
  assert.equal(out.filledCount, 2);
  assert.ok(out.actions.every(a => a.verified));
  assert.equal(f.city.value, field.value);
  assert.equal(f.radios[0].getAttribute("aria-checked"), null);
  assert.equal(f.radios[1].getAttribute("aria-checked"), "true");
  assert.equal(f.clicks(), 0);
  assert.equal((await f.run([field, radio])).skippedExistingCount, 2);
});

test("user answer before inspection or on focus survives", async () => {
  const f = fixture();
  f.city.value = "already typed";
  const result = await f.run([field]);
  assert.equal(result.status, "REVIEW_REQUIRED");
  assert.equal(f.city.value, "already typed");
  assert.equal(result.filledCount, 0);
  await assert.rejects(f.run([field], { submit: true }), /Conflicting/);
  assert.equal(f.clicks(), 0);
  f.city.value = "";
  f.city.focus = () => { f.city.value = "just typed"; };
  await assert.rejects(f.run([field]), /Preserving draft/);
  assert.equal(f.city.value, "just typed");
});

test("page key tracks same-URL steps and ignores answers", async () => {
  const f = fixture();
  const { afterState, pageKey: key } = await f.run([field]);
  afterState.fields[0].value = "changed";
  assert.equal(pageKey(afterState), key);
  f.heading.innerText = "Step 2";
  await assert.rejects(f.run([radio], {}, key), /Stale page/);
  assert.equal(f.radios[1].getAttribute("aria-checked"), null);
});

test("late edits and missing questions do not erase user answers", async () => {
  const f = fixture();
  await assert.rejects(f.run([field, { match: "Gone", value: "x" }]), /No unique/);
  assert.equal(f.city.value, "");
  const long = "x".repeat(500);
  f.city.value = long + "A";
  const result = await f.run([{ ...field, value: long + "B" }]);
  assert.equal(result.status, "REVIEW_REQUIRED");
  assert.equal(f.city.value, long + "A");
});

test("an ignored click or reverted edit fails before navigation", async () => {
  const f = fixture();
  f.radios[1].click = () => {};
  await assert.rejects(f.run([radio], { submit: true }), /Read-back failed/);
  f.city.blur = () => { f.city.value = ""; };
  await assert.rejects(f.run([field], { submit: true }), /Read-back failed/);
  assert.equal(f.clicks(), 0);
});

test("unchanged page, vanished button and old receipts cannot confirm success", async () => {
  const f = fixture();
  await assert.rejects(f.run([], { submit: true }), /SUBMIT_UNCONFIRMED/);
  assert.equal(f.clicks(), 1);
  const receipt = { visibleTextPreview: "Your response has been recorded.", buttons: [] };
  assert.equal(checkSubmission({}, { buttons: [] }), false);
  assert.equal(checkSubmission(receipt, receipt), false);
  assert.throws(() => checkSubmission({}, { ...receipt, alerts: ["Required"] }), /validation/);
  assert.throws(() => checkSubmission({}, { ...receipt, hasCaptcha: true }), /CAPTCHA/);
  f.button.click = () => { f.document.body.innerText = receipt.visibleTextPreview; f.document.buttons = []; };
  assert.equal((await f.run([], { submit: true })).status, "SUBMIT_DONE");
});

test("Next requires a changed step", async () => {
  const f = fixture();
  f.button.innerText = "Next";
  await assert.rejects(f.run([], { clickNext: true }), /Next step unconfirmed/);
  f.button.click = () => { f.heading.innerText = "Step 2"; };
  assert.equal((await f.run([], { clickNext: true })).navEvent.action, "clickNext");
});
