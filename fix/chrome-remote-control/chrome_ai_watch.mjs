#!/usr/bin/env node
/**
 * Reusable zero-gap Chrome AI Control (CDP) watcher for WSL2 / Windows Node 24.
 * Connects to Chrome (AI Control) on 127.0.0.1:<port> (default 9223), polls the
 * matching tab + Colab outputframe iframes on a real wall-clock interval, keeps
 * the tab awake, writes atomic status snapshots, and exits immediately when a
 * requested completion condition holds (or on disconnect with --fail-on-disconnect).
 */
import fs from "node:fs";
import path from "node:path";
import os from "node:os";

export function slotToPort(slot) {
  const n = Number(slot);
  if (!Number.isInteger(n) || n < 1) {
    throw new Error(`invalid --slot: ${slot}`);
  }
  return 9222 + n;
}

export function parseArgs(argv) {
  const defaultPort = process.env.CHROME_AI_PORT
    ? Number(process.env.CHROME_AI_PORT)
    : process.env.CHROME_AI_SLOT
      ? slotToPort(process.env.CHROME_AI_SLOT)
      : 9223;
  const opts = {
    slot: process.env.CHROME_AI_SLOT ? Number(process.env.CHROME_AI_SLOT) : 1,
    port: defaultPort,
    all: false,
    targetId: "",
    urlMatch: "colab.research.google.com",
    interval: 30,
    maxSeconds: 0,
    once: false,
    statusFile: "",
    keepAwake: null,
    untilFile: "",
    untilUploadDone: false,
    untilText: "",
    untilIdle: false,
    failOnDisconnect: false,
    selftest: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`missing value for ${a}`);
      return argv[++i];
    };
    if (a === "--slot") {
      opts.slot = Number(next());
      opts.port = slotToPort(opts.slot);
    } else if (a.startsWith("--slot=")) {
      opts.slot = Number(a.slice("--slot=".length));
      opts.port = slotToPort(opts.slot);
    } else if (a === "--all") opts.all = true;
    else if (a === "--port") opts.port = Number(next());
    else if (a === "--target-id") opts.targetId = next();
    else if (a === "--url-match") opts.urlMatch = next();
    else if (a === "--interval") opts.interval = Number(next());
    else if (a === "--max-seconds") opts.maxSeconds = Number(next());
    else if (a === "--once") opts.once = true;
    else if (a === "--status-file") opts.statusFile = next();
    else if (a === "--keep-awake") opts.keepAwake = true;
    else if (a === "--no-keep-awake") opts.keepAwake = false;
    else if (a === "--until-file") opts.untilFile = next();
    else if (a === "--until-upload-done") opts.untilUploadDone = true;
    else if (a === "--until-text") opts.untilText = next();
    else if (a === "--until-idle") opts.untilIdle = true;
    else if (a === "--fail-on-disconnect") opts.failOnDisconnect = true;
    else if (a === "--selftest") opts.selftest = true;
    else if (a === "-h" || a === "--help") {
      console.log(
        "Usage: chrome-ai-watch [--slot N] [--all] [--port N] [--target-id ID] [--url-match SUBSTR] [--interval SEC] " +
        "[--max-seconds SEC] [--once] [--status-file PATH] [--keep-awake|--no-keep-awake] " +
        "[--until-file PATH] [--until-upload-done] [--until-text REGEX] [--until-idle] " +
        "[--fail-on-disconnect] [--selftest]"
      );
      process.exitCode = 0;
      return null;
    } else {
      throw new Error(`unknown option: ${a}`);
    }
  }
  if (!Number.isFinite(opts.port) || opts.port <= 0) throw new Error(`invalid --port: ${opts.port}`);
  if (opts.all && !opts.once && !opts.selftest) throw new Error("--all requires --once");
  if (!Number.isFinite(opts.interval) || opts.interval < 5) opts.interval = Math.max(5, Number(opts.interval) || 30);
  if (!Number.isFinite(opts.maxSeconds) || opts.maxSeconds < 0) opts.maxSeconds = 0;
  if (opts.keepAwake === null) opts.keepAwake = !opts.once;
  return opts;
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

export function parseColabState(mainText, iframeTexts) {
  const combined = [mainText || "", ...(iframeTexts || [])].join("\n");
  const lines = combined.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);

  // Badge: RAM / Disk indicator or GPU type when connected
  let badge = "";
  const ramLine = lines.find((l) => /\bRAM\b/i.test(l) && /\bDisk\b/i.test(l));
  if (ramLine) {
    badge = ramLine.slice(0, 80);
  } else {
    const ramIdx = lines.findIndex((l) => /\bRAM\b/i.test(l));
    const diskIdx = lines.findIndex((l) => /\bDisk\b/i.test(l));
    if (ramIdx >= 0 && diskIdx >= 0 && Math.abs(diskIdx - ramIdx) <= 3) {
      badge = lines.slice(Math.min(ramIdx, diskIdx), Math.max(ramIdx, diskIdx) + 1).join(" | ").slice(0, 80);
    } else {
      const gpuLine = lines.find((l) => /\b(H100|A100|L4|G4|T4)\b/.test(l) && /(Python|RAM|System|GPU)/i.test(l));
      if (gpuLine) badge = gpuLine.slice(0, 80);
    }
  }

  // Executing state
  const execMatch = combined.match(/\bExecuting\s*\([^)]+\)|\bExecuting\b/i);
  const executing = Boolean(execMatch);

  // Upload progress (e.g., "91% done" or "100% done")
  const pctMatches = [...combined.matchAll(/(\d{1,3})%\s*done/gi)];
  let uploadPct = null;
  if (pctMatches.length > 0) {
    uploadPct = Number(pctMatches[pctMatches.length - 1][1]);
  }
  const hasUploadedMarker = /\bUPLOADED:\s*\{/.test(combined);
  const hasIncompleteUpload = pctMatches.some((m) => Number(m[1]) < 100);
  const uploadDone = (uploadPct === 100 || hasUploadedMarker) && !hasIncompleteUpload;

  // Disconnected check: explicit disconnect text or Connect/Reconnect button without active RAM/Disk badge
  const explicitDisconnect = /\bRuntime disconnected\b|\bDisconnected due to inactivity\b/i.test(combined);
  const reconnectOnly = !badge && lines.some((l) => /^(Connect|Reconnect)$/i.test(l));
  const disconnected = explicitDisconnect || reconnectOnly;

  const tail = lines.slice(-6).join(" | ").slice(0, 260);
  return { badge, executing, uploadPct, uploadDone, disconnected, tail, combined };
}

export async function isFileStable(filePath) {
  if (!filePath) return false;
  if (!fs.existsSync(filePath)) return false;
  if (fs.existsSync(`${filePath}.crdownload`)) return false;
  let st1;
  try {
    st1 = fs.statSync(filePath);
  } catch {
    return false;
  }
  if (!st1.isFile() || st1.size <= 0) return false;
  await sleep(1000);
  if (fs.existsSync(`${filePath}.crdownload`)) return false;
  let st2;
  try {
    st2 = fs.statSync(filePath);
  } catch {
    return false;
  }
  return st2.isFile() && st2.size === st1.size && st2.size > 0;
}

export async function closeWs(ws) {
  if (!ws) return;
  if (ws.readyState === WebSocket.CLOSED) return;
  await new Promise((resolve) => {
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      resolve();
    };
    const timer = setTimeout(finish, 300);
    if (typeof timer.unref === "function") timer.unref();
    try {
      ws.addEventListener("close", () => {
        clearTimeout(timer);
        finish();
      }, { once: true });
      ws.addEventListener("error", () => {
        clearTimeout(timer);
        finish();
      }, { once: true });
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      } else {
        clearTimeout(timer);
        finish();
      }
    } catch {
      clearTimeout(timer);
      finish();
    }
  });
}

async function cdpEval(wsUrl, expression, timeoutMs = 8000) {
  const ws = new WebSocket(wsUrl);
  try {
    await new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(new Error("WebSocket connect timeout")), timeoutMs);
      ws.addEventListener("open", () => {
        clearTimeout(t);
        resolve();
      }, { once: true });
      ws.addEventListener("error", (ev) => {
        clearTimeout(t);
        reject(new Error(`WebSocket error: ${ev?.message || "connect failed"}`));
      }, { once: true });
    });

    return await new Promise((resolve, reject) => {
      const id = 1;
      const t = setTimeout(() => reject(new Error("CDP Runtime.evaluate timeout")), timeoutMs);
      const onMsg = (ev) => {
        try {
          const msg = JSON.parse(String(ev.data));
          if (msg.id === id) {
            clearTimeout(t);
            ws.removeEventListener("message", onMsg);
            if (msg.error) reject(new Error(JSON.stringify(msg.error)));
            else resolve(msg.result?.result?.value);
          }
        } catch {
          // ignore unrelated events
        }
      };
      ws.addEventListener("message", onMsg);
      ws.send(JSON.stringify({
        id,
        method: "Runtime.evaluate",
        params: { expression, returnByValue: true, awaitPromise: false },
      }));
    });
  } finally {
    await closeWs(ws);
  }
}

async function fetchPages(port) {
  const res = await fetch(`http://127.0.0.1:${port}/json/list`, {
    signal: AbortSignal.timeout(8000),
  });
  if (!res.ok) throw new Error(`CDP /json/list HTTP ${res.status}`);
  return await res.json();
}

function selectTarget(pages, opts) {
  const pageList = pages.filter((p) => p.type === "page");
  if (opts.targetId) {
    return pageList.find((p) => p.id === opts.targetId) || null;
  }
  if (opts.urlMatch) {
    const m = pageList.find((p) => (p.url || "").includes(opts.urlMatch));
    if (m) return m;
  }
  return pageList[0] || null;
}

async function probeOnce(opts) {
  const pages = await fetchPages(opts.port);
  const page = selectTarget(pages, opts);
  if (!page) {
    return { found: false, targetId: opts.targetId || "", url: "", title: "", mainText: "", iframeTexts: [] };
  }

  const expr = opts.keepAwake
    ? `(() => { try { window.dispatchEvent(new Event('mousemove')); } catch (_) {} return document.body ? document.body.innerText : ''; })()`
    : `(() => document.body ? document.body.innerText : '')()`;
  const mainText = String((await cdpEval(page.webSocketDebuggerUrl, expr)) || "");

  const iframes = pages.filter(
    (p) => p.type === "iframe" && (p.url || "").includes("outputframe.html") && (!page.id || !p.parentId || p.parentId === page.id)
  );
  const iframeTexts = [];
  for (const ifr of iframes) {
    if (!ifr.webSocketDebuggerUrl) continue;
    try {
      const txt = await cdpEval(ifr.webSocketDebuggerUrl, `(() => document.body ? document.body.innerText : '')()`, 5000);
      if (txt) iframeTexts.push(String(txt));
    } catch {
      // an iframe may navigate/close mid-poll; ignore and continue
    }
  }
  return {
    found: true,
    targetId: page.id,
    url: page.url || "",
    title: page.title || "",
    mainText,
    iframeTexts,
  };
}

export async function evaluateExitCondition(opts, snap, tick) {
  if (!snap.found) {
    return opts.failOnDisconnect ? { code: 3, event: "tab_missing" } : null;
  }
  if (opts.failOnDisconnect && snap.disconnected) {
    return { code: 3, event: "runtime_disconnected" };
  }
  if (opts.untilFile && (await isFileStable(opts.untilFile))) {
    return { code: 0, event: "file_ready" };
  }
  if (opts.untilUploadDone && snap.uploadDone) {
    return { code: 0, event: "upload_done" };
  }
  if (opts.untilText) {
    const re = new RegExp(opts.untilText);
    if (re.test(snap.combined)) {
      return { code: 0, event: "text_matched" };
    }
  }
  if (opts.untilIdle && tick >= 1 && !snap.executing && !snap.disconnected) {
    return { code: 0, event: "idle" };
  }
  return null;
}

async function runSelftest() {
  const assert = (cond, msg) => {
    if (!cond) throw new Error(`SELFTEST FAIL: ${msg}`);
  };
  // 1. Parse executing + RAM/Disk + upload progress
  const s1 = parseColabState("RAM 4.2 / 53.0 GB\nDisk 38.1 / 235.7 GB\nExecuting (1m 23s)", ["Saving foo.tar.gz 91% done"]);
  assert(s1.badge.includes("RAM"), "badge should capture RAM/Disk");
  assert(s1.executing === true, "executing should be true");
  assert(s1.uploadPct === 91 && s1.uploadDone === false, "91% should not mark uploadDone");
  assert(s1.disconnected === false, "active RAM/Disk should not be disconnected");

  // 2. Upload 100% done
  const s2 = parseColabState("RAM 4.2 / 53.0 GB\nDisk 38.1 / 235.7 GB", ["foo.tar.gz 100% done\nUPLOADED: {'foo': 123}"]);
  assert(s2.uploadPct === 100 && s2.uploadDone === true, "100% + UPLOADED should mark uploadDone");

  // 3. Disconnected
  const s3 = parseColabState("Runtime disconnected\nReconnect", []);
  assert(s3.disconnected === true, "Runtime disconnected should set disconnected=true");

  // 4. File stability check
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "chrome-watch-test-"));
  try {
    const f = path.join(tmp, "out.tar.gz");
    assert((await isFileStable(f)) === false, "missing file not stable");
    fs.writeFileSync(f, "hello world");
    fs.writeFileSync(`${f}.crdownload`, "partial");
    assert((await isFileStable(f)) === false, "crdownload present -> not stable");
    fs.unlinkSync(`${f}.crdownload`);
    assert((await isFileStable(f)) === true, "complete non-empty file -> stable");

    // 5. Exit condition evaluation
    const statusPath = path.join(tmp, "nested", "status.json");
    writeJsonAtomic(statusPath, { ok: true, tick: 1 });
    assert(JSON.parse(fs.readFileSync(statusPath, "utf8")).ok === true, "atomic status write");

    const hitText = await evaluateExitCondition({ untilText: "DONE_MARKER" }, { found: true, ...s2, combined: "all DONE_MARKER" }, 1);
    assert(hitText && hitText.code === 0 && hitText.event === "text_matched", "untilText should match");
    const hitDisc = await evaluateExitCondition({ failOnDisconnect: true }, { found: true, ...s3 }, 1);
    assert(hitDisc && hitDisc.code === 3 && hitDisc.event === "runtime_disconnected", "failOnDisconnect should exit 3");
    const hitIdle = await evaluateExitCondition({ untilIdle: true }, { found: true, ...s2 }, 1);
    assert(hitIdle && hitIdle.code === 0 && hitIdle.event === "idle", "untilIdle should exit 0 when not executing");

    // 6. Multi-slot & --all flag validation
    assert(slotToPort(1) === 9223 && slotToPort(2) === 9224, "slotToPort mapping");
    const pSlot = parseArgs(["--slot", "2", "--once"]);
    assert(pSlot.slot === 2 && pSlot.port === 9224 && pSlot.once === true, "--slot 2 should set port 9224");
    const pAll = parseArgs(["--all", "--once"]);
    assert(pAll.all === true && pAll.once === true, "--all --once should parse");
    let threwAllWithoutOnce = false;
    try {
      parseArgs(["--all"]);
    } catch {
      threwAllWithoutOnce = true;
    }
    assert(threwAllWithoutOnce, "--all without --once must throw");
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  console.log("chrome_ai_watch selftest: ok");
}

async function probeAllSlotsOnce(opts) {
  const slots = [1, 2];
  const slotResults = await Promise.all(
    slots.map(async (slot) => {
      const port = slotToPort(slot);
      let raw;
      let probeErr = "";
      try {
        raw = await probeOnce({ ...opts, port, targetId: "" });
      } catch (err) {
        raw = { found: false, targetId: "", url: "", title: "", mainText: "", iframeTexts: [] };
        probeErr = err.message;
      }
      const parsed = parseColabState(raw.mainText, raw.iframeTexts);
      return {
        slot,
        port,
        ts: new Date().toISOString(),
        found: raw.found,
        target_id: raw.targetId,
        url: raw.url,
        title: raw.title,
        badge: parsed.badge,
        executing: parsed.executing,
        upload_pct: parsed.uploadPct,
        disconnected: parsed.disconnected,
        tail: parsed.tail,
        event: raw.found ? "once" : "tab_missing",
        error: probeErr,
      };
    })
  );
  const payload = {
    ts: new Date().toISOString(),
    slots: slotResults,
  };
  writeJsonAtomic(opts.statusFile, payload);
  console.log(JSON.stringify(payload, null, 2));
  return slotResults.some((s) => s.found) ? 0 : 1;
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(`chrome-ai-watch: ${err.message}`);
    process.exitCode = 2;
    return;
  }
  if (!opts) return;
  if (opts.selftest) {
    await runSelftest();
    process.exitCode = 0;
    return;
  }
  if (opts.all && opts.once) {
    process.exitCode = await probeAllSlotsOnce(opts);
    return;
  }

  const startedAt = Date.now();
  let tick = 0;
  while (true) {
    tick++;
    const elapsedS = Math.round((Date.now() - startedAt) / 1000);
    let raw;
    let probeErr = "";
    try {
      raw = await probeOnce(opts);
    } catch (err) {
      raw = { found: false, targetId: opts.targetId || "", url: "", title: "", mainText: "", iframeTexts: [] };
      probeErr = err.message;
    }

    const parsed = parseColabState(raw.mainText, raw.iframeTexts);
    const snap = {
      ts: new Date().toISOString(),
      tick,
      elapsed_s: elapsedS,
      found: raw.found,
      target_id: raw.targetId,
      url: raw.url,
      title: raw.title,
      badge: parsed.badge,
      executing: parsed.executing,
      upload_pct: parsed.uploadPct,
      uploadDone: parsed.uploadDone,
      disconnected: parsed.disconnected,
      tail: parsed.tail,
      combined: parsed.combined,
      error: probeErr,
    };

    const hit = opts.once ? { code: raw.found ? 0 : 1, event: raw.found ? "once" : "tab_missing" } : await evaluateExitCondition(opts, snap, tick);
    const outObj = {
      ts: snap.ts,
      tick: snap.tick,
      elapsed_s: snap.elapsed_s,
      found: snap.found,
      target_id: snap.target_id,
      url: snap.url,
      title: snap.title,
      badge: snap.badge,
      executing: snap.executing,
      upload_pct: snap.upload_pct,
      disconnected: snap.disconnected,
      tail: snap.tail,
      event: hit ? hit.event : "watching",
      error: snap.error,
    };
    writeJsonAtomic(opts.statusFile, outObj);

    if (opts.once) {
      console.log(JSON.stringify(outObj, null, 2));
      process.exitCode = hit.code;
      return;
    }

    console.log(
      `[${outObj.ts}] tick=${tick} elapsed=${elapsedS}s found=${outObj.found} exec=${outObj.executing} ` +
      `upload=${outObj.upload_pct ?? "-"}% disc=${outObj.disconnected} event=${outObj.event} ` +
      `badge=${JSON.stringify(outObj.badge)}`
    );

    if (hit) {
      process.exitCode = hit.code;
      return;
    }
    if (opts.maxSeconds > 0 && elapsedS >= opts.maxSeconds) {
      process.exitCode = 124;
      return;
    }
    await sleep(opts.interval * 1000);
  }
}

main().catch((err) => {
  console.error(`chrome-ai-watch error: ${err?.stack || err}`);
  process.exitCode = 1;
});
