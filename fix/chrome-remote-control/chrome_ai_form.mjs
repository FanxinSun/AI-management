#!/usr/bin/env node
/**
 * Swift, single-tab Chrome AI Control (CDP) web-form inspector & batch filler
 * for WSL2 / Windows Node 24 (`chrome-ai-form`).
 *
 * Eliminates:
 *  1. `about:blank` -> close tab churn (`Target.createTarget("about:blank")` loops)
 *  2. Opening the target page and closing/reloading it between probe and fill
 *  3. Multi-minute stalls writing 200-line raw-CDP `.mjs` boilerplate per turn
 *  4. Overwriting fields the user has already filled (`preserveExisting: true` default)
 *  5. Stale file-input `nodeId` bugs on React/Tally/Google Forms (`objectId` + upload wait)
 */
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";

export function slotToPort(slot) {
  const n = Number(slot);
  if (!Number.isInteger(n) || n < 1) {
    throw new Error(`invalid --slot: ${slot}`);
  }
  return 9222 + n;
}

export function normalizeWinPath(p) {
  if (!p) return p;
  const s = String(p);
  const m = s.match(/^\/mnt\/([a-zA-Z])\/(.*)$/);
  if (m) {
    return `${m[1].toUpperCase()}:\\${m[2].replace(/\//g, "\\")}`;
  }
  return s;
}

export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function writeJsonAtomic(filePath, obj) {
  if (!filePath) return;
  const dir = path.dirname(filePath);
  if (dir && !fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
  const partial = `${filePath}.${process.pid}.partial`;
  fs.writeFileSync(partial, JSON.stringify(obj, null, 2) + "\n", "utf8");
  fs.renameSync(partial, filePath);
}

export function parseKeyVal(raw, flagName) {
  const eq = raw.indexOf("=");
  if (eq <= 0) {
    throw new Error(`${flagName} expects KEY=VALUE, got: ${raw}`);
  }
  return { key: raw.slice(0, eq).trim(), value: raw.slice(eq + 1) };
}

export function parseArgs(argv) {
  const defaultPort = process.env.CHROME_AI_PORT
    ? Number(process.env.CHROME_AI_PORT)
    : process.env.CHROME_AI_SLOT
      ? slotToPort(process.env.CHROME_AI_SLOT)
      : 9223;
  const opts = {
    cmd: "",
    url: "",
    slot: process.env.CHROME_AI_SLOT ? Number(process.env.CHROME_AI_SLOT) : 1,
    port: defaultPort,
    urlMatch: "",
    targetId: "",
    pageKey: "",
    specFile: "",
    inlineFields: [],
    overwrite: false,
    clickNext: false,
    submit: false,
    focus: null,
    outFile: "",
    timeoutMs: 15000,
    selftest: false,
  };

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`missing value for ${a}`);
      return argv[++i];
    };
    if (a === "--selftest") {
      opts.selftest = true;
    } else if (a === "-h" || a === "--help") {
      console.log(
        [
          "Usage:",
          "  chrome-ai-form open <url> [--slot 1|2] [--timeout-ms 15000] [--out schema.json]",
          "  chrome-ai-form inspect [--slot 1|2] [--url-match SUBSTR | --target-id ID] [--out snap.json]",
          "  chrome-ai-form fill [--slot 1|2] --target-id ID --page-key KEY [--spec spec.json]",
          "                      [--set 'Label=Value'] [--radio 'Question=Option'] [--select 'Question=Option']",
          "                      [--check 'Label'] [--uncheck 'Label'] [--file 'Label=/path/to/file']",
          "                      [--overwrite] [--click-next] [--submit] [--out receipt.json]",
          "  chrome-ai-form cleanup-blanks [--slot 1|2]",
          "  chrome-ai-form --selftest",
        ].join("\n")
      );
      process.exitCode = 0;
      return null;
    } else if (!opts.cmd && !a.startsWith("-")) {
      opts.cmd = a;
      if (a === "open" && i + 1 < argv.length && !argv[i + 1].startsWith("-")) {
        opts.url = argv[++i];
      }
    } else if (opts.cmd === "open" && !opts.url && !a.startsWith("-")) {
      opts.url = a;
    } else if (a === "--slot") {
      opts.slot = Number(next());
      opts.port = slotToPort(opts.slot);
    } else if (a.startsWith("--slot=")) {
      opts.slot = Number(a.slice("--slot=".length));
      opts.port = slotToPort(opts.slot);
    } else if (a === "--port") {
      opts.port = Number(next());
    } else if (a === "--url-match") {
      opts.urlMatch = next();
    } else if (a === "--target-id") {
      opts.targetId = next();
    } else if (a === "--page-key") {
      opts.pageKey = next();
      if (!/^[0-9a-f]{24}$/.test(opts.pageKey)) throw new Error("invalid --page-key");
    } else if (a === "--spec") {
      opts.specFile = next();
    } else if (a === "--set") {
      const kv = parseKeyVal(next(), "--set");
      opts.inlineFields.push({ match: kv.key, type: "text", value: kv.value });
    } else if (a === "--radio") {
      const kv = parseKeyVal(next(), "--radio");
      opts.inlineFields.push({ match: kv.key, type: "radio", option: kv.value });
    } else if (a === "--select") {
      const kv = parseKeyVal(next(), "--select");
      opts.inlineFields.push({ match: kv.key, type: "select", option: kv.value });
    } else if (a === "--check") {
      opts.inlineFields.push({ match: next(), type: "checkbox", checked: true });
    } else if (a === "--uncheck") {
      opts.inlineFields.push({ match: next(), type: "checkbox", checked: false });
    } else if (a === "--file") {
      const kv = parseKeyVal(next(), "--file");
      opts.inlineFields.push({ match: kv.key, type: "file", path: normalizeWinPath(kv.value) });
    } else if (a === "--overwrite") {
      opts.overwrite = true;
    } else if (a === "--click-next") {
      opts.clickNext = true;
    } else if (a === "--submit") {
      opts.submit = true;
    } else if (a === "--focus") {
      opts.focus = true;
    } else if (a === "--no-focus") {
      opts.focus = false;
    } else if (a === "--out") {
      opts.outFile = next();
    } else if (a === "--timeout-ms") {
      opts.timeoutMs = Number(next());
    } else {
      throw new Error(`unknown argument: ${a}`);
    }
  }

  if (opts.selftest) return opts;
  if (!["open", "inspect", "fill", "cleanup-blanks"].includes(opts.cmd)) {
    throw new Error(`expected subcommand (open | inspect | fill | cleanup-blanks | --selftest), got: '${opts.cmd}'`);
  }
  if (opts.cmd === "open" && !opts.url) {
    throw new Error("chrome-ai-form open requires <url>");
  }
  if (opts.cmd === "fill") {
    if (!opts.targetId && !opts.urlMatch) throw new Error("fill needs a target. Inspect the intended tab first");
    if ((opts.pageKey || opts.submit) && !opts.targetId) throw new Error("use --target-id from open or inspect");
    if (opts.submit && !opts.pageKey) throw new Error("--submit requires the reviewed --page-key");
    if (!Number.isFinite(opts.timeoutMs) || opts.timeoutMs <= 0) throw new Error("Invalid --timeout-ms");
  }
  if (opts.focus === null) {
    opts.focus = opts.cmd === "open" || opts.cmd === "fill";
  }
  return opts;
}

export function isBlankTabUrl(u) {
  const s = String(u || "").trim().toLowerCase();
  return s === "" || s === "about:blank" || s.startsWith("chrome://newtab") || s.startsWith("chrome://startpageshared");
}

function unique(matches, what) {
  if (matches.length > 1) throw new Error(`Ambiguous ${what}. Inspect and choose a unique target`);
  return matches[0] || null;
}

export function pickTargetTab(targets, { targetId = "", urlMatch = "", preferUrl = "" } = {}) {
  const pages = (targets || []).filter((t) => t && t.type === "page");
  if (targetId) {
    const exact = pages.find((t) => t.id === targetId);
    if (exact) return { tab: exact, mode: "exact_target_id" };
    throw new Error(`target-id ${targetId} not found among ${pages.length} open page tab(s)`);
  }
  if (preferUrl) {
    const exact = unique(pages.filter((t) => t.url === preferUrl), "tab URL");
    if (exact) return { tab: exact, mode: "reused_matching_url" };
  }
  if (urlMatch) {
    const needle = urlMatch.toLowerCase();
    const matched = unique(pages.filter((t) => String(t.url || "").toLowerCase().includes(needle) || String(t.title || "").toLowerCase().includes(needle)), "tab match");
    if (matched) return { tab: matched, mode: "reused_url_match" };
    throw new Error("No matching open page tab");
  }
  if (preferUrl) {
    const blank = pages.find((t) => isBlankTabUrl(t.url));
    if (blank) return { tab: blank, mode: "reused_blank_tab" };
    return { tab: null, mode: "create_direct_tab" };
  }
  const nonBlank = pages.filter((t) => !isBlankTabUrl(t.url));
  if (nonBlank.length > 0) {
    return { tab: nonBlank[0], mode: "first_active_page" };
  }
  if (pages.length > 0) {
    return { tab: pages[0], mode: "first_page" };
  }
  return { tab: null, mode: "none" };
}

export function mergeFillSpec(opts, envSpecB64 = "") {
  let spec = {
    preserveExisting: !opts.overwrite,
    fields: [],
    clickNext: opts.clickNext,
    submit: opts.submit,
  };
  let rawJson = "";
  if (envSpecB64) {
    rawJson = Buffer.from(envSpecB64, "base64").toString("utf8");
  } else if (opts.specFile) {
    rawJson = fs.readFileSync(opts.specFile, "utf8");
  }
  if (rawJson) {
    const parsed = JSON.parse(rawJson);
    if (!opts.overwrite && (parsed.preserveExisting === false || parsed.fields?.some(f => f.overwrite === true)))
      throw new Error("A spec cannot disable draft protection. Explicit --overwrite required");
    if (Array.isArray(parsed.fields)) {
      spec.fields.push(
        ...parsed.fields.map((f) => ({
          ...f,
          path: f.path ? normalizeWinPath(f.path) : f.path,
        }))
      );
    }
    if (parsed.clickNext === true) spec.clickNext = true;
    if (parsed.submit && !opts.submit) throw new Error("A spec cannot authorize submission. Explicit --submit required");
  }
  if (opts.inlineFields.length > 0) {
    spec.fields.push(...opts.inlineFields);
  }
  if (spec.clickNext && spec.submit) throw new Error("Choose either Next or Submit");
  if (!spec.fields.length && !spec.clickNext && !spec.submit) throw new Error("Empty fill request");
  return spec;
}

class CDPClient {
  constructor(wsUrl) {
    this.ws = new WebSocket(wsUrl);
    this.seq = 0;
    this.pending = new Map();
  }
  async connect(timeoutMs = 5000) {
    this.ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(typeof ev.data === "string" ? ev.data : String(ev.data));
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve, reject } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) reject(new Error(JSON.stringify(msg.error)));
          else resolve(msg.result);
        }
      } catch {}
    };
    let connTimer = null;
    try {
      await Promise.race([
        new Promise((res, rej) => {
          this.ws.onopen = res;
          this.ws.onerror = (e) => rej(new Error(`WebSocket error connecting to ${this.ws.url}: ${e?.message || "failed"}`));
        }),
        new Promise((_, rej) => {
          connTimer = setTimeout(() => rej(new Error(`WebSocket connect timeout (${timeoutMs}ms)`)), timeoutMs);
          if (connTimer?.unref) connTimer.unref();
        }),
      ]);
    } finally {
      if (connTimer) clearTimeout(connTimer);
    }
  }
  call(method, params = {}, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      const id = ++this.seq;
      const timer = setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error(`CDP timeout (${timeoutMs}ms) on ${method}`));
        }
      }, timeoutMs);
      this.pending.set(id, {
        resolve: (v) => {
          clearTimeout(timer);
          resolve(v);
        },
        reject: (e) => {
          clearTimeout(timer);
          reject(e);
        },
      });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async evalJS(expression, timeoutMs = 15000) {
    const r = await this.call(
      "Runtime.evaluate",
      { expression, returnByValue: true, awaitPromise: true },
      timeoutMs
    );
    if (r.exceptionDetails) {
      const desc = r.exceptionDetails.exception?.description || r.exceptionDetails.text || JSON.stringify(r.exceptionDetails);
      throw new Error(`DOM JS error: ${desc}`);
    }
    return r.result?.value;
  }
  async closeClean() {
    let closeTimer = null;
    try {
      if (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING) {
        await Promise.race([
          new Promise((res) => {
            this.ws.onclose = res;
            this.ws.close();
          }),
          new Promise((res) => {
            closeTimer = setTimeout(res, 250);
            if (closeTimer?.unref) closeTimer.unref();
          }),
        ]);
      }
    } catch {
    } finally {
      if (closeTimer) clearTimeout(closeTimer);
    }
  }
}

// Browser-side DOM introspection script supporting standard HTML, React, Tally, Typeform, Zindi, and Google Forms ARIA widgets.
const JS_INSPECT_DOM = `(() => {
  const norm = (s) => String(s || "").replace(/\\s+/g, " ").trim();
  const isVisible = (el) => {
    if (!el) return false;
    if (el.type === "file") return true;
    const st = window.getComputedStyle(el);
    if (st.display === "none" || st.visibility === "hidden") return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 || r.height > 0;
  };
  const labelByIds = (attr) => {
    if (!attr) return "";
    return attr.split(/\\s+/).map((id) => {
      const n = document.getElementById(id);
      return n ? norm(n.innerText || n.textContent) : "";
    }).filter(Boolean).join(" ");
  };
  const questionContainer = (el) =>
    el.closest('[role="listitem"], [data-params], [data-block-id], .tally-block, fieldset, section, div[class*="question" i], div[class*="field" i]');
  const resolveLabel = (el) => {
    const ariaLbl = norm(el.getAttribute("aria-label"));
    const byId = labelByIds(el.getAttribute("aria-labelledby"));
    let htmlLbl = "";
    if (el.id) {
      const l = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
      if (l) htmlLbl = norm(l.innerText);
    }
    if (!htmlLbl) {
      const wrap = el.closest("label");
      if (wrap) htmlLbl = norm(wrap.innerText);
    }
    const q = questionContainer(el);
    let qHead = "";
    if (q) {
      const h = q.querySelector('[role="heading"], h1, h2, h3, h4, legend, label');
      qHead = h ? norm(h.innerText) : norm(q.innerText).slice(0, 180);
    }
    return byId || ariaLbl || htmlLbl || qHead || norm(el.getAttribute("placeholder")) || norm(el.getAttribute("name")) || el.id || "";
  };
  const buildSelector = (el, fallbackIdx) => {
    if (el.id) return "#" + CSS.escape(el.id);
    if (el.getAttribute("name")) {
      const sel = el.tagName.toLowerCase() + '[name="' + CSS.escape(el.getAttribute("name")) + '"]';
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    if (el.getAttribute("aria-label")) {
      const sel = el.tagName.toLowerCase() + '[aria-label="' + CSS.escape(el.getAttribute("aria-label")) + '"]';
      if (document.querySelectorAll(sel).length === 1) return sel;
    }
    return "idx:" + fallbackIdx;
  };

  const fields = [];
  let idx = 0;
  // Hidden controls from an earlier step must not retain a live index.
  for (const old of document.querySelectorAll('[data-cai-idx]')) old.removeAttribute("data-cai-idx");

  // 1. Standard inputs, textareas, selects, contenteditable
  const rawControls = [...document.querySelectorAll('input:not([type="hidden"]), textarea, select, [contenteditable="true"]')];
  for (const el of rawControls) {
    if (!isVisible(el)) continue;
    const tag = el.tagName.toLowerCase();
    const rawType = (el.getAttribute("type") || (tag === "input" ? "text" : tag === "textarea" ? "textarea" : tag === "select" ? "select" : "contenteditable")).toLowerCase();
    if (["submit", "button", "reset", "image"].includes(rawType)) continue;
    const myIdx = idx++;
    el.setAttribute("data-cai-idx", String(myIdx));
    let val = "";
    let userFilled = false;
    let options = undefined;
    if (rawType === "checkbox" || rawType === "radio") {
      val = Boolean(el.checked);
      userFilled = Boolean(el.checked);
    } else if (rawType === "file") {
      const names = el.files ? [...el.files].map((f) => f.name) : [];
      val = names;
      userFilled = names.length > 0;
    } else if (tag === "select") {
      val = el.value || "";
      userFilled = Boolean(val);
      options = [...el.options].map((o) => ({ value: o.value, text: norm(o.innerText), selected: o.selected }));
    } else if (el.getAttribute("contenteditable") === "true") {
      val = el.innerText || "";
      userFilled = val.length > 0;
    } else {
      val = el.value || "";
      userFilled = val.length > 0;
    }
    fields.push({
      idx: myIdx,
      selector: buildSelector(el, myIdx),
      kind: rawType,
      tag,
      label: resolveLabel(el).slice(0, 240),
      name: el.getAttribute("name") || "",
      radioValue: rawType === "radio" ? el.value : undefined,
      id: el.id || "",
      placeholder: el.getAttribute("placeholder") || "",
      required: Boolean(el.required || el.getAttribute("aria-required") === "true"),
      disabled: Boolean(el.disabled || el.readOnly || el.getAttribute("aria-disabled") === "true"),
      accept: rawType === "file" ? (el.getAttribute("accept") || "") : undefined,
      value: typeof val === "string" ? val.slice(0, 500) : val,
      valueLength: typeof val === "string" ? val.length : undefined,
      userFilled,
      options,
    });
  }

  // 2. ARIA radio groups (e.g., Google Forms [role="radiogroup"] or [role="radio"])
  const radioGroups = [...document.querySelectorAll('[role="radiogroup"]')];
  for (const rg of radioGroups) {
    if (!isVisible(rg)) continue;
    const radios = [...rg.querySelectorAll('[role="radio"]')];
    if (radios.length === 0) continue;
    const myIdx = idx++;
    rg.setAttribute("data-cai-idx", String(myIdx));
    const opts = radios.map((r, rIdx) => {
      r.setAttribute("data-cai-subidx", String(rIdx));
      const text = norm(r.getAttribute("aria-label") || r.getAttribute("data-value") || r.innerText || r.closest("label")?.innerText);
      const checked = r.getAttribute("aria-checked") === "true";
      return { text, checked };
    });
    const active = opts.find((o) => o.checked);
    fields.push({
      idx: myIdx,
      selector: "idx:" + myIdx,
      kind: "aria-radiogroup",
      tag: rg.tagName.toLowerCase(),
      label: resolveLabel(rg).slice(0, 240),
      required: Boolean(rg.getAttribute("aria-required") === "true" || resolveLabel(rg).includes("*")),
      disabled: rg.getAttribute("aria-disabled") === "true",
      value: active ? active.text : "",
      userFilled: Boolean(active),
      options: opts,
    });
  }

  // 3. Standalone ARIA checkboxes ([role="checkbox"] not backed by <input>)
  const ariaCbs = [...document.querySelectorAll('[role="checkbox"]')].filter((el) => el.tagName.toLowerCase() !== "input");
  for (const cb of ariaCbs) {
    if (!isVisible(cb)) continue;
    const myIdx = idx++;
    cb.setAttribute("data-cai-idx", String(myIdx));
    const checked = cb.getAttribute("aria-checked") === "true";
    const itemLbl = norm(cb.getAttribute("aria-label") || cb.getAttribute("data-answer-value") || cb.closest("label")?.innerText || resolveLabel(cb));
    fields.push({
      idx: myIdx,
      selector: "idx:" + myIdx,
      kind: "aria-checkbox",
      tag: cb.tagName.toLowerCase(),
      label: itemLbl.slice(0, 240),
      required: false,
      disabled: cb.getAttribute("aria-disabled") === "true",
      value: checked,
      userFilled: checked,
    });
  }

  // 4. ARIA listboxes (e.g., Google Forms [role="listbox"])
  const ariaLbs = [...document.querySelectorAll('[role="listbox"]')];
  for (const lb of ariaLbs) {
    if (!isVisible(lb)) continue;
    const myIdx = idx++;
    lb.setAttribute("data-cai-idx", String(myIdx));
    const opts = [...lb.querySelectorAll('[role="option"]')].map((o) => ({
      text: norm(o.getAttribute("data-value") || o.innerText),
      selected: o.getAttribute("aria-selected") === "true",
      isPlaceholder: !o.getAttribute("data-value") && /^choose|select/i.test(norm(o.innerText)),
    }));
    const sel = opts.find((o) => o.selected && !o.isPlaceholder);
    fields.push({
      idx: myIdx,
      selector: "idx:" + myIdx,
      kind: "aria-listbox",
      tag: lb.tagName.toLowerCase(),
      label: resolveLabel(lb).slice(0, 240),
      required: Boolean(lb.getAttribute("aria-required") === "true" || resolveLabel(lb).includes("*")),
      disabled: lb.getAttribute("aria-disabled") === "true",
      value: sel ? sel.text : "",
      userFilled: Boolean(sel),
      options: opts.filter((o) => !o.isPlaceholder).map((o) => o.text),
    });
  }

  // Uploaded file cards (Tally / Google Forms / Dropzone)
  const uploadedCards = [...document.querySelectorAll('div[title], [data-file-name], a[href*="drive.google.com"]')]
    .map((el) => norm(el.getAttribute("title") || el.getAttribute("data-file-name") || el.innerText))
    .filter((t) => /\\.(pdf|zip|csv|tar\\.gz|tgz|ipynb|py|docx|png|jpg)$/i.test(t));

  const buttons = [...document.querySelectorAll('button, [role="button"], input[type="submit"]')]
    .filter(isVisible)
    .map((b) => ({
      text: norm(b.innerText || b.value || b.getAttribute("aria-label")).slice(0, 100),
      disabled: Boolean(b.disabled || b.getAttribute("aria-disabled") === "true"),
      type: b.getAttribute("type") || "",
    }))
    .filter((b) => b.text);

  const alerts = [...document.querySelectorAll('[role="alert"], [class*="error" i]')]
    .filter(isVisible)
    .map((e) => norm(e.innerText))
    .filter((t) => t.length > 0 && t.length < 300);

  // Active CAPTCHA gate check (ignore passive Google Forms footer disclaimer "This form was created... reCAPTCHA")
  const hasActiveCaptchaIframe = Boolean(
    document.querySelector('iframe[src*="recaptcha/api2/bframe"], iframe[src*="hcaptcha.com"], iframe[src*="challenges.cloudflare.com"]') &&
    isVisible(document.querySelector('iframe[src*="recaptcha/api2/bframe"], iframe[src*="hcaptcha.com"], iframe[src*="challenges.cloudflare.com"]'))
  );
  const bodyTxt = document.body ? document.body.innerText : "";
  const hasChallengeBanner = /verify you are human|complete the security check|cloudflare turnstile/i.test(bodyTxt);

  return {
    url: location.href,
    title: document.title,
    headings: [...document.querySelectorAll('h1,h2,[role="heading"]')].filter(isVisible).map(h => norm(h.innerText).slice(0, 240)),
    readyState: document.readyState,
    hasCaptcha: Boolean(hasActiveCaptchaIframe || hasChallengeBanner),
    fieldCount: fields.length,
    userFilledCount: fields.filter((f) => f.userFilled).length,
    uploadedCards: [...new Set(uploadedCards)],
    fields,
    buttons: buttons.slice(0, 40),
    alerts: [...new Set(alerts)].slice(0, 20),
    visibleTextPreview: norm(bodyTxt).slice(0, 2500),
  };
})()`;

// The key identifies the current page, including same-URL form steps. Answers
// stay out of it so a user can keep typing without invalidating the batch.
export function pageKey(snap) {
  const controls = snap.fields.map(f => [f.kind, f.label, f.name, f.id, f.selector, f.radioValue]);
  const page = [snap.url, snap.title, snap.headings, controls, snap.buttons.map(b => b.text)];
  return createHash("sha256").update(JSON.stringify(page)).digest("hex").slice(0, 24);
}

const normalize = s => String(s ?? "").trim().replace(/\s+/g, " ").toLowerCase();

export function matchFieldEntry(fields, item) {
  const kinds = {
    checkbox: ["checkbox", "aria-checkbox"], radio: ["radio", "aria-radiogroup"],
    select: ["select", "aria-listbox"], file: ["file"],
    text: ["text", "textarea", "contenteditable", "email", "tel", "url", "number", "search", "date", "time", "datetime-local"]
  };
  const type = normalize(item.type);
  if (type && !Object.hasOwn(kinds, type)) throw new Error("Unknown field type");
  let choices = fields.filter(f => !type || kinds[type].includes(f.kind));
  let constrained = false;
  if (item.idx != null) {
    choices = choices.filter(f => f.idx === Number(item.idx));
    constrained = true;
  }
  if (item.selector) {
    choices = choices.filter(f => f.selector === item.selector || (f.id && "#" + f.id === item.selector));
    constrained = true;
  }
  const raw = String(item.match || "").trim();
  if (!raw) return constrained ? unique(choices, "field selector") : null;
  if (/^idx:\d+$/.test(raw)) return unique(choices.filter(f => f.idx === Number(raw.slice(4))), "field index");
  if (raw.startsWith("#")) return unique(choices.filter(f => f.id === raw.slice(1)), "field id");

  const needle = normalize(raw);
  const names = f => [f.label, f.name, f.id, f.placeholder].map(normalize);
  const exact = choices.filter(f => names(f).includes(needle));
  if (exact.length > 1 && type === "radio" && exact.every(f => f.kind === "radio")) {
    const desired = normalize(item.option ?? item.value);
    return unique(exact.filter(f => [f.radioValue, f.label].map(normalize).includes(desired)), "radio option");
  }
  if (exact.length || constrained) return unique(exact, "field");
  return unique(choices.filter(f => names(f).some(n => n.includes(needle))), "field fragment");
}

function checkPage(snap) {
  if (snap?.hasCaptcha) {
    const error = new Error("E3_STOP: CAPTCHA detected. Leaving the tab open");
    error.exitCode = 3;
    throw error;
  }
  return snap;
}

export function checkSubmission(before, after) {
  checkPage(after);
  if (after.alerts?.length) throw new Error("Form validation error after submit");
  const hasReceipt = s => /\b(?:your response has been recorded|thanks for completing (?:this|the) form|submission received|form (?:has been )?submitted successfully)\b/i.test(s.visibleTextPreview || "");
  return hasReceipt(after) && !hasReceipt(before) &&
    !after.buttons.some(b => /^(Submit|Send|提交)$/i.test(b.text));
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status} fetching ${url}`);
  return await res.json();
}

async function waitForHydratedDom(pws, timeoutMs) {
  const deadline = Date.now() + Math.max(1500, timeoutMs);
  while (Date.now() < deadline) {
    const last = checkPage(await pws.evalJS(JS_INSPECT_DOM, 8000));
    const nonRedirect = last && !String(last.url || "").includes("ct.sendgrid.net");
    if (
      nonRedirect &&
      (last.readyState === "complete" || last.readyState === "interactive") &&
      (last.fieldCount > 0 || last.buttons.length > 0 || (last.readyState === "complete" && last.visibleTextPreview))
    ) {
      // Brief 180ms settle check in case SPA hydration adds remaining inputs
      await sleep(180);
      const settled = await pws.evalJS(JS_INSPECT_DOM, 8000);
      if (checkPage(settled) && pageKey(settled) === pageKey(last)) return settled;
      continue;
    }
    await sleep(180);
  }
  throw new Error("Page did not stabilize. Inspect again before acting");
}

// Run inside the page. Recheck the live element, choose the option and make
// the edit in the same JavaScript task. Never clear a focused field over CDP.
function editControl(el, field, item, overwrite) {
  const norm = v => String(v ?? "").trim().replace(/\s+/g, " ").toLowerCase();
  const wanted = norm(item.option ?? item.value);
  const choose = (options, labels) => {
    const matches = Array.from(options).filter(o => wanted && labels(o).map(norm).includes(wanted));
    if (matches.length !== 1 || matches[0].disabled || matches[0].getAttribute("aria-disabled") === "true")
      throw new Error("Need one enabled, exact option");
    return matches[0];
  };
  const change = () => {
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    el.blur();
  };
  const kind = field.kind;
  if (kind === "checkbox" || kind === "aria-checkbox") {
    const checked = kind === "checkbox" ? el.checked : el.getAttribute("aria-checked") === "true";
    const value = item.checked ?? true;
    if (typeof value !== "boolean") throw new Error("Expected boolean checkbox state");
    if (checked !== value) el.click();
    return { value };
  }
  if (kind === "radio") {
    if (!wanted || ![el.value, field.label].map(norm).includes(wanted)) throw new Error("Wrong radio option");
    if (!el.checked) el.click();
    return { value: true };
  }
  if (kind === "aria-radiogroup") {
    const label = r => r.getAttribute("aria-label") || r.getAttribute("data-value") || r.innerText || r.closest("label")?.innerText;
    const target = choose(el.querySelectorAll('[role="radio"]'), r => [label(r)]);
    const value = label(target);
    if (target.getAttribute("aria-checked") !== "true") target.click();
    return { value };
  }
  if (kind === "select") {
    const opt = choose(el.options, o => [o.value, o.innerText]);
    el.selectedIndex = opt.index;
    change();
    return { value: opt.value };
  }
  if (kind === "aria-listbox") {
    const roots = [el, document.getElementById(el.getAttribute("aria-controls") || el.getAttribute("aria-owns"))].filter(Boolean);
    const opts = new Set(roots.flatMap(root => [...root.querySelectorAll('[role="option"]')]));
    const visible = [...opts].filter(o => o.getClientRects().length);
    const label = o => o.getAttribute("data-value") || o.innerText;
    const opt = choose(visible, o => [label(o), o.innerText]);
    const value = label(opt);
    opt.click();
    return { value };
  }
  if (typeof item.value !== "string" && typeof item.value !== "number") throw new Error("Missing text value");
  const text = String(item.value);
  const editable = el.getAttribute("contenteditable") === "true";
  el.focus({ preventScroll: true });
  if (!el.isConnected || el.disabled || el.readOnly) throw new Error("Field changed during focus");
  if (!overwrite && (editable ? el.innerText : el.value)) throw new Error("Already edited during focus. Preserving draft");
  if (editable) el.innerText = text;
  else {
    const proto = el.tagName.toLowerCase() === "textarea" ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, text);
  }
  change();
  return { length: text.length };
}

// Rebuild the index in the same task as the edit. A previous element may
// have been replaced or hidden by a conditional section or user navigation.
function liveControl(snap, expected, overwrite) {
  if (snap.hasCaptcha || snap.url !== expected.url || JSON.stringify(snap.headings) !== JSON.stringify(expected.headings))
    throw new Error("Page changed. Inspect again");
  const f = snap.fields[expected.idx];
  if (!f || f.disabled || ["kind", "label", "selector", "name", "id", "radioValue"].some(k => f[k] !== expected[k]))
    throw new Error("Field changed. Inspect again");
  const el = document.querySelector('[data-cai-idx="' + f.idx + '"]');
  if (!el) throw new Error("Missing control");
  if (!overwrite && (f.userFilled || (f.kind === "radio" && el.name &&
      [...document.querySelectorAll('input[type="radio"]')].some(r => r.name === el.name && r.form === el.form && r.checked))))
    throw new Error("Field changed. Preserving current answer");
  if (!overwrite && f.kind === "file" && snap.uploadedCards.some(name => !expected.cards.includes(name)))
    throw new Error("Attachment changed. Inspect again");
  return el;
}

async function fillSingleField(pws, field, item, preserveExisting, snap) {
  const overwrite = !preserveExisting;

  // Preserve existing live user input unless overwrite is explicitly requested!
  if (!overwrite && field.userFilled) {
    return {
      match: item.match || item.selector || `idx:${field.idx}`,
      idx: field.idx,
      label: field.label,
      kind: field.kind,
      status: "skipped_existing",
      preservedValue: field.value,
    };
  }

  if (field.disabled) {
    throw new Error(`Target field '${field.label}' (idx:${field.idx}) is disabled/readOnly`);
  }
  const { idx, kind, label, selector, name, id, radioValue } = field;
  const expected = { idx, kind, label, selector, name, id, radioValue, url: snap.url, headings: snap.headings, cards: snap.uploadedCards };
  const live = `(${liveControl})(${JS_INSPECT_DOM},${JSON.stringify(expected)},${overwrite})`;

  // 1. File Upload (`input[type="file"]`) via fresh objectId + DOM.setFileInputFiles
  if (field.kind === "file" || item.type === "file") {
    const winFile = normalizeWinPath(item.path || item.value);
    if (!winFile || !fs.existsSync(winFile)) {
      throw new Error(`File to attach does not exist on Windows path: ${winFile}`);
    }
    const baseName = winFile.split(/[/\\]/).pop();
    const alreadyCard = snap.uploadedCards.includes(baseName);
    if (!overwrite && alreadyCard) {
      return {
        match: item.match || `idx:${field.idx}`,
        idx: field.idx,
        label: field.label,
        kind: "file",
        status: "skipped_existing_card",
        file: baseName,
      };
    }
    if (!overwrite && snap.uploadedCards.length && snap.fields.filter(f => f.kind === "file").length === 1)
      throw new Error("Another attachment is present. Preserving existing files");

    await pws.call("DOM.enable");
    const objRes = await pws.call("Runtime.evaluate", {
      expression: live,
      returnByValue: false,
    });
    if (objRes.exceptionDetails || !objRes?.result?.objectId) {
      throw new Error(`Could not resolve live objectId for file input idx:${field.idx} (${field.label})`);
    }
    await pws.call("DOM.setFileInputFiles", {
      objectId: objRes.result.objectId,
      files: [winFile],
    });
    await pws.evalJS(`(() => {
      const el = document.querySelector('[data-cai-idx="${field.idx}"]');
      if (el) {
        el.dispatchEvent(new Event("input", { bubbles: true }));
        el.dispatchEvent(new Event("change", { bubbles: true }));
      }
    })()`);

    // Poll up to 60s for upload progress spinners/bars to settle
    const upDeadline = Date.now() + 60000;
    let attachedOk = false;
    while (Date.now() < upDeadline) {
      await sleep(250);
      const st = await pws.evalJS(`(() => {
        const el = document.querySelector('[data-cai-idx="${field.idx}"]');
        const hasInputFile = Boolean(el && el.files && el.files.length > 0);
        const txt = document.body ? document.body.innerText : "";
        const hasName = txt.includes(${JSON.stringify(baseName)}) || Boolean(document.querySelector('div[title=' + ${JSON.stringify(JSON.stringify(baseName))} + ']'));
        const uploading = /uploading|\\b\\d{1,2}%\\b/i.test(txt);
        const activeBars = [...document.querySelectorAll('[role="progressbar"], progress')].filter((p) => (p.getAttribute("aria-label") || "") !== "Form progress").length;
        const fileErr = /exceeds the .* file limit|file type is not allowed|failed to upload/i.test(txt);
        return { hasInputFile, hasName, uploading, activeBars, fileErr };
      })()`);
      if (st.fileErr) throw new Error(`Portal rejected uploaded file ${baseName}`);
      if ((st.hasInputFile || st.hasName) && !st.uploading && st.activeBars === 0) {
        attachedOk = true;
        break;
      }
    }
    if (!attachedOk) {
      throw new Error(`Timed out waiting for file upload completion of ${baseName}`);
    }
    return {
      match: item.match || `idx:${field.idx}`,
      idx: field.idx,
      label: field.label,
      kind: "file",
      status: "attached",
      file: baseName,
    };
  }

  if (kind === "aria-listbox") {
    await pws.evalJS(`(${live}).click()`);
    await sleep(180);
  }
  const result = await pws.evalJS(`(${editControl})(${live},${JSON.stringify({ kind, label })},${JSON.stringify(item)},${overwrite})`);
  await sleep(kind.startsWith("aria-") ? 100 : 50);
  return { idx, label, kind, status: "filled", ...result };
}

function matchesAnswer(field, item, action, snap) {
  if (!field || field.kind !== action.kind || field.label !== action.label) return false;
  const value = field.value;
  if (field.kind === "file") {
    const name = String(item.path || item.value).split(/[/\\]/).pop();
    return value.includes(name) || snap.uploadedCards.includes(name);
  }
  if (field.kind.endsWith("checkbox")) return value === (item.checked ?? true);
  if (field.kind === "radio") return value === true && [field.radioValue,field.label].map(normalize).includes(normalize(item.option ?? item.value));
  if (["aria-radiogroup", "aria-listbox", "select"].includes(field.kind)) {
    const requested = normalize(item.option ?? item.value);
    if (action.status === "filled") return normalize(value) === normalize(action.value);
    return normalize(value) === requested || (field.kind === "select" && field.options.some(o => o.selected && normalize(o.text) === requested));
  }
  const text = String(item.value ?? "");
  return field.valueLength === text.length && value === text.slice(0, 500);
}

async function clickActionBtn(pws, regexSource, actionLabel, before) {
  // Compare ordered values without depending on object key order.
  function reviewState(s) {
    return [s.url, s.title, s.headings, s.uploadedCards,
      s.buttons.map(b => [b.text, b.disabled]),
      s.fields.map(f => [f.idx, f.kind, f.selector, f.label, f.name, f.id, f.disabled, f.value, f.valueLength])];
  }
  const clicked = await pws.evalJS(`(() => {
    const live = ${JS_INSPECT_DOM};
    const before = ${JSON.stringify(reviewState(before))};
    if (live.hasCaptcha || live.alerts.length || JSON.stringify((${reviewState})(live)) !== JSON.stringify(before))
      throw new Error("Page changed before navigation. Inspect again");
    const re = new RegExp(${JSON.stringify(regexSource)}, "i");
    const norm = (s) => String(s || "").replace(/\\s+/g, " ").trim();
    const btns = [...document.querySelectorAll('button, [role="button"], input[type="submit"]')].filter((b) => {
      const st = window.getComputedStyle(b);
      const r = b.getBoundingClientRect();
      return st.display !== "none" && st.visibility !== "hidden" && (r.width > 0 || r.height > 0) && !b.disabled && b.getAttribute("aria-disabled") !== "true";
    });
    const matches = btns.filter((b) => re.test(norm(b.innerText || b.value || b.getAttribute("aria-label"))));
    if (matches.length > 1) throw new Error("Ambiguous button");
    const match = matches[0];
    if (!match) return { ok: false, available: btns.map((b) => norm(b.innerText || b.value || b.getAttribute("aria-label"))).filter(Boolean) };
    match.scrollIntoView({ block: "center", behavior: "instant" });
    match.click();
    return { ok: true, text: norm(match.innerText || match.value || match.getAttribute("aria-label")) };
  })()`);
  if (!clicked?.ok) {
    throw new Error(`Could not find enabled ${actionLabel} button (available: ${(clicked?.available || []).join(", ")})`);
  }
  return clicked;
}

export async function runSelfTest() {
  // Compile browser DOM script in V8 to guarantee zero template-escaping syntax errors
  new Function("return " + JS_INSPECT_DOM);
  if (slotToPort(1) !== 9223 || slotToPort(2) !== 9224) throw new Error("slotToPort failed");
  if (normalizeWinPath("/mnt/d/foo/bar.zip") !== "D:\\foo\\bar.zip") throw new Error("normalizeWinPath failed");
  if (!isBlankTabUrl("about:blank") || !isBlankTabUrl("chrome://newtab/") || isBlankTabUrl("https://example.invalid")) {
    throw new Error("isBlankTabUrl failed");
  }

  // Test persistent tab reuse & blank-tab reuse priority (zero tab churn!)
  const fakeTargets = [
    { id: "t_blank", type: "page", url: "about:blank", title: "" },
    { id: "t_form", type: "page", url: "https://example.invalid/forms/d/e/123/viewform", title: "Demo Form" },
  ];
  const r1 = pickTargetTab(fakeTargets, { preferUrl: "https://example.invalid/forms/d/e/123/viewform" });
  if (r1.tab?.id !== "t_form" || r1.mode !== "reused_matching_url") throw new Error("reuse matching URL failed");

  const r2 = pickTargetTab(fakeTargets, { preferUrl: "https://example.invalid/forms/other" });
  if (r2.tab?.id !== "t_blank" || r2.mode !== "reused_blank_tab") throw new Error("reuse blank tab failed");

  const r3 = pickTargetTab([{ id: "t_form", type: "page", url: "https://example.invalid", title: "Zindi" }], {
    preferUrl: "https://example.invalid/forms/other",
  });
  if (r3.tab !== null || r3.mode !== "create_direct_tab") throw new Error("direct tab creation fallback failed");

  // Test field matching & preserveExisting merging
  const schema = [
    { idx: 0, selector: "#u", id: "u", name: "username", kind: "text", label: "Username or Team Name", userFilled: true, value: "DemoTeam" },
    { idx: 1, selector: "idx:1", kind: "aria-listbox", label: "Environment you ran your code in", userFilled: false, value: "" },
    { idx: 2, selector: "idx:2", kind: "file", label: "Upload your solution CSV", userFilled: false, value: [] },
    { idx: 3, selector: "idx:3", kind: "aria-radiogroup", label: "External data", userFilled: false, value: "" },
  ];
  if (matchFieldEntry(schema, { match: "username" })?.idx !== 0) throw new Error("text label match failed");
  if (matchFieldEntry(schema, { match: "Environment", type: "select" })?.idx !== 1) throw new Error("aria-listbox match failed");
  if (matchFieldEntry(schema, { match: "solution CSV", type: "file" })?.idx !== 2) throw new Error("file match failed");
  if (matchFieldEntry(schema, { match: "External data", type: "radio" })?.idx !== 3) throw new Error("aria-radiogroup without name/id match failed");

  const parsedOpts = parseArgs([
    "fill",
    "--target-id",
    "t_form",
    "--page-key",
    "0123456789abcdef01234567",
    "--slot",
    "2",
    "--set",
    "Username=DemoTeam",
    "--select",
    "Environment=Linux",
    "--file",
    "solution CSV=/mnt/d/sub.csv",
  ]);
  const merged = mergeFillSpec(parsedOpts);
  if (parsedOpts.port !== 9224 || !merged.preserveExisting || merged.fields.length !== 3 || merged.fields[2].path !== "D:\\sub.csv") {
    throw new Error("parseArgs / mergeFillSpec failed");
  }

  console.log("chrome-ai-form selftest: ok");
}

export async function executeFill(pws, opts, spec) {
  let snap = await waitForHydratedDom(pws, opts.timeoutMs);
  const initialKey = pageKey(snap);
  if (opts.pageKey && opts.pageKey !== initialKey) throw new Error("Stale page key. Inspect this tab again");
  const actions = [];
  // Reject ambiguous or missing targets before the first write. Conditional
  // questions that appear later belong to the next inspected batch.
  const targets = spec.fields.map(item => {
    const field = matchFieldEntry(snap.fields, item);
    if (!field) throw new Error("No unique matching field on this page. Inspect again");
    return field;
  });
  if (new Set(targets.map(f => f.idx)).size !== targets.length) throw new Error("Duplicate field in batch");

  const read = async () => checkPage(await pws.evalJS(JS_INSPECT_DOM, 8000));
  for (const [i, item] of spec.fields.entries()) {
    const field = matchFieldEntry(snap.fields, item);
    if (pageKey(snap) !== initialKey || field?.idx !== targets[i].idx)
      throw new Error("Page changed during fill. Inspect existing edits before continuing");
    const act = await fillSingleField(pws, field, item, spec.preserveExisting, snap);
    actions.push(act);
    snap = await read();
  }
  if (actions.length) {
    await sleep(180);
    snap = await read();
  }
  for (const [i, act] of actions.entries()) {
    const item = spec.fields[i];
    const current = matchFieldEntry(snap.fields, item);
    act.verified = matchesAnswer(current, item, act, snap);
    if (act.verified && current.valueLength > 500) {
      const full = await pws.evalJS(`(() => {
        const el = document.querySelector('[data-cai-idx="${current.idx}"]');
        return !!el && (el.getAttribute("contenteditable") === "true" ? el.innerText : el.value) === ${JSON.stringify(String(item.value))};
      })()`);
      act.verified = full === true;
    }
    if (!act.verified && !act.status.startsWith("skipped_existing"))
      throw new Error(`Read-back failed for field ${act.idx}. Inspect before retrying`);
  }
  const conflicts = actions.filter(a => !a.verified).length;
  let navEvent = null;
  if (spec.clickNext || spec.submit) {
    if (conflicts || snap.alerts.length || pageKey(snap) !== initialKey)
      throw new Error("Conflicting values, validation errors or changed page. Review before continuing");
    if (spec.clickNext) {
      const clicked = await clickActionBtn(pws, "^(Next|Continue|下一页|继续)$", "Next/Continue", snap);
      await sleep(350);
      snap = await waitForHydratedDom(pws, opts.timeoutMs);
      if (pageKey(snap) === initialKey || snap.alerts.length) throw new Error("Next step unconfirmed. Inspect this tab");
      navEvent = { action: "clickNext", button: clicked.text };
    } else {
      const before = snap;
      const clicked = await clickActionBtn(pws, "^(Submit|Send|提交)$", "Submit", before);
      const deadline = Date.now() + opts.timeoutMs;
      while (Date.now() < deadline) {
        await sleep(400);
        snap = await read();
        if (checkSubmission(before, snap)) {
          navEvent = { action: "submit", button: clicked.text };
          break;
        }
      }
      if (!navEvent) throw new Error("SUBMIT_UNCONFIRMED. Check the site for a receipt before any retry");
    }
  }
  return {
    status: spec.submit ? "SUBMIT_DONE" : (conflicts || snap.alerts.length) ? "REVIEW_REQUIRED" : "FILL_READY",
    pageKey: pageKey(snap), preserveExisting: spec.preserveExisting,
    actionsCount: actions.length, conflicts,
    filledCount: actions.filter(a => a.status === "filled" || a.status === "attached").length,
    skippedExistingCount: actions.filter(a => a.status.startsWith("skipped_existing")).length,
    actions, navEvent, afterState: snap,
  };
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (!opts) return;
  if (opts.selftest) {
    await runSelfTest();
    return;
  }

  const baseHttp = `http://127.0.0.1:${opts.port}`;
  let ver;
  try {
    ver = await fetchJson(`${baseHttp}/json/version`);
  } catch (e) {
    throw new Error(
      `Chrome AI Control slot ${opts.slot} (port ${opts.port}) is not running; run 'chrome-ai --slot ${opts.slot} --ensure' first (${e.message})`
    );
  }

  if (opts.cmd === "cleanup-blanks") {
    const targets = await fetchJson(`${baseHttp}/json/list`);
    const pages = targets.filter((t) => t.type === "page");
    const realPages = pages.filter((t) => !isBlankTabUrl(t.url));
    const blanks = pages.filter((t) => isBlankTabUrl(t.url));
    const toClose = realPages.length > 0 ? blanks : blanks.slice(1);
    const bws = new CDPClient(ver.webSocketDebuggerUrl);
    await bws.connect();
    for (const b of toClose) {
      try {
        await bws.call("Target.closeTarget", { targetId: b.id });
      } catch {}
    }
    await bws.closeClean();
    const out = { closedBlankTabs: toClose.length, remainingRealTabs: realPages.length };
    writeJsonAtomic(opts.outFile, out);
    console.log(JSON.stringify(out, null, 2));
    return;
  }

  let targets = await fetchJson(`${baseHttp}/json/list`);
  let chosen;
  let tabAction = "";

  if (opts.cmd === "open") {
    const pick = pickTargetTab(targets, {
      targetId: opts.targetId,
      urlMatch: opts.urlMatch,
      preferUrl: opts.url,
    });
    if (pick.tab) {
      chosen = pick.tab;
      tabAction = pick.mode;
    } else {
      const bws = new CDPClient(ver.webSocketDebuggerUrl);
      await bws.connect();
      const created = await bws.call("Target.createTarget", { url: opts.url });
      await bws.closeClean();
      await sleep(150);
      targets = await fetchJson(`${baseHttp}/json/list`);
      chosen = targets.find((t) => t.id === created.targetId);
      tabAction = "created_persistent_tab";
    }
    if (!chosen) throw new Error("Failed to acquire target page tab");

    const pws = new CDPClient(chosen.webSocketDebuggerUrl || `ws://127.0.0.1:${opts.port}/devtools/page/${chosen.id}`);
    await pws.connect();
    try {
      await pws.call("Page.enable");
      await pws.call("Runtime.enable");
      if (opts.focus) await pws.call("Page.bringToFront");
      if (tabAction === "exact_target_id" && chosen.url !== opts.url && !isBlankTabUrl(chosen.url)) {
        throw new Error("Refusing to navigate a different live page. Inspect the tab instead");
      }
      if (tabAction === "reused_blank_tab" || (tabAction === "exact_target_id" && isBlankTabUrl(chosen.url))) {
        await pws.call("Page.navigate", { url: opts.url });
      }
      const snap = await waitForHydratedDom(pws, opts.timeoutMs);
      const out = {
        status: "OPEN_READY",
        slot: opts.slot,
        port: opts.port,
        targetId: chosen.id,
        pageKey: pageKey(snap),
        tabAction,
        ...snap,
      };
      writeJsonAtomic(opts.outFile, out);
      console.log(JSON.stringify(out, null, 2));
    } finally {
      // NEVER close the tab! Disconnect CDP client cleanly so the tab stays open on screen.
      await pws.closeClean();
    }
    return;
  }

  if (opts.cmd === "inspect") {
    const pick = pickTargetTab(targets, { targetId: opts.targetId, urlMatch: opts.urlMatch });
    if (!pick.tab) throw new Error(`No open page tab found on port ${opts.port}`);
    const pws = new CDPClient(pick.tab.webSocketDebuggerUrl || `ws://127.0.0.1:${opts.port}/devtools/page/${pick.tab.id}`);
    await pws.connect();
    try {
      await pws.call("Runtime.enable");
      if (opts.focus) {
        await pws.call("Page.enable");
        await pws.call("Page.bringToFront");
      }
      const snap = await waitForHydratedDom(pws, opts.timeoutMs);
      const out = {
        status: "INSPECT_OK",
        slot: opts.slot,
        port: opts.port,
        targetId: pick.tab.id,
        pageKey: pageKey(snap),
        tabAction: pick.mode,
        ...snap,
      };
      writeJsonAtomic(opts.outFile, out);
      console.log(JSON.stringify(out, null, 2));
    } finally {
      await pws.closeClean();
    }
    return;
  }

  if (opts.cmd === "fill") {
    const spec = mergeFillSpec(opts, process.env.CHROME_AI_SPEC_B64 || "");
    const pick = pickTargetTab(targets, { targetId: opts.targetId, urlMatch: opts.urlMatch });
    if (!pick.tab) throw new Error(`No open page tab found on port ${opts.port}`);

    const pws = new CDPClient(pick.tab.webSocketDebuggerUrl || `ws://127.0.0.1:${opts.port}/devtools/page/${pick.tab.id}`);
    await pws.connect();
    try {
      await pws.call("Page.enable");
      await pws.call("Runtime.enable");
      if (opts.focus) await pws.call("Page.bringToFront");

      const result = await executeFill(pws, opts, spec);
      const out = { slot: opts.slot, port: opts.port, targetId: pick.tab.id, ...result };
      writeJsonAtomic(opts.outFile, out);
      console.log(JSON.stringify(out, null, 2));
      if (out.status === "REVIEW_REQUIRED") process.exitCode = 4;
    } finally {
      await pws.closeClean();
    }
  }
}

const isMain = (() => {
  try {
    const argv1 = (process.argv[1] || "").replace(/\\/g, "/").toLowerCase();
    return argv1.split("/").pop() === "chrome_ai_form.mjs";
  } catch {
    return true;
  }
})();

if (isMain) {
  main().catch((err) => {
    console.error(`chrome-ai-form error: ${err?.message || String(err)}`);
    process.exitCode = err?.exitCode || 1;
  });
}
