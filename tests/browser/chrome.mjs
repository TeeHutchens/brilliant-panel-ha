// A minimal headless Chrome driver over the DevTools protocol, with nothing to install: Node's own
// WebSocket and fetch. Enough to load a page and evaluate code in it (the tests click with
// element.click() and read the DOM, shadow roots included).
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

/** Where Chrome usually is: $CHROME_PATH first, then macOS and Linux (GitHub's Ubuntu runners). */
const CANDIDATES = [
  process.env.CHROME_PATH,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].filter(Boolean);

const START_TIMEOUT_MS = 15000;

/** @returns {string|undefined} the first Chrome binary that exists */
export function findChrome() {
  return CANDIDATES.find((p) => existsSync(p));
}

/**
 * Start headless Chrome and open one page.
 * @param {string} binary path to Chrome
 * @returns {Promise<{evaluate: (expr: string) => Promise<any>, goto: (url: string) => Promise<void>, close: () => Promise<void>}>}
 */
export async function launch(binary) {
  const profile = mkdtempSync(join(tmpdir(), "bk-chrome-"));
  const proc = spawn(binary, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
    "--no-first-run", "--no-default-browser-check", "--window-size=540,1000", "about:blank"],
  { stdio: ["ignore", "ignore", "pipe"] });
  const wsBrowser = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Chrome did not start")), START_TIMEOUT_MS);
    let err = "";
    proc.stderr.on("data", (d) => {
      err += d;
      const m = err.match(/DevTools listening on (ws:\/\/\S+)/);
      if (m) { clearTimeout(timer); resolve(m[1]); }
    });
    proc.on("exit", (code) => reject(new Error(`Chrome exited (${code}): ${err}`)));
  });
  const port = new URL(wsBrowser).port;
  const target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page");
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });

  let nextId = 1;
  const pending = new Map();
  const waiters = [];
  ws.onmessage = (msg) => {
    const m = JSON.parse(msg.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    else if (m.method) for (const w of waiters.splice(0)) w(m);
  };
  const send = (method, params = {}) => new Promise((resolve) => {
    const id = nextId++;
    pending.set(id, resolve);
    ws.send(JSON.stringify({ id, method, params }));
  });
  await send("Page.enable");

  return {
    /** Load a URL and wait for its load event. */
    async goto(url) {
      const loaded = new Promise((resolve) => {
        const wait = (m) => (m.method === "Page.loadEventFired" ? resolve() : waiters.push(wait));
        waiters.push(wait);
      });
      await send("Page.navigate", { url });
      await loaded;
    },
    /** Evaluate an expression (promises awaited) and return its JSON value; page errors throw. */
    async evaluate(expression) {
      const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
      if (r.result.exceptionDetails) {
        throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text);
      }
      return r.result.result.value;
    },
    /** A PNG of the whole page (for looking at a failure, or a picture for the docs). */
    async screenshot() {
      const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
      return Buffer.from(r.result.data, "base64");
    },
    /** Stop Chrome, then delete its profile (only once it has exited: it writes there until then). */
    async close() {
      ws.close();
      const exited = new Promise((resolve) => proc.once("exit", resolve));
      proc.kill();
      await exited;
      rmSync(profile, { recursive: true, force: true, maxRetries: 3 });
    },
  };
}
