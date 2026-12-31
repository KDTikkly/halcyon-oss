// Optional Node 22+ helper. One explicit loopback target per process, no shell,
// remote endpoints, page-supplied scripts, or evaluation requests from callers.
import { createInterface } from "node:readline";

const [port, id] = process.argv[2].split(":");
let socket, sequence = 0, context;
const pending = new Map();

async function connect() {
  if (!/^[1-9]\d{0,4}$/.test(port) || !/^[0-9a-f]{32}$/i.test(id))
    throw Error("Invalid CDP target");
  const res = await fetch("http://127.0.0.1:" + port + "/json/list",
    {redirect: "error", signal: AbortSignal.timeout(3000)});
  const page = (await res.json()).find(t => t.type === "page" && t.id === id);
  if (!page || !/^https?:\/\//i.test(page.url)) throw Error("No matching HTTP(S) tab");
  socket = new WebSocket("ws://127.0.0.1:" + port + "/devtools/page/" + id);
  await new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.onerror = () => reject(Error("Chrome connection failed"));
    socket.onclose = () => {
      for (const fn of pending.values()) fn({error: true});
      pending.clear();
    };
    socket.onmessage = event => {
      const msg = JSON.parse(event.data);
      pending.get(msg.id)?.(msg);
    };
  });
}

function call(method, params = {}) {
  return new Promise((resolve, reject) => {
    const key = ++sequence;
    const timer = setTimeout(() => {
      pending.delete(key);
      reject(Error("CDP timeout"));
    }, 5000);
    pending.set(key, msg => {
      clearTimeout(timer);
      pending.delete(key);
      if (msg.error || msg.result?.exceptionDetails) reject(Error("Page changed; look again"));
      else resolve(msg.result);
    });
    socket.send(JSON.stringify({id:key, method, params}));
  });
}

// Runs in a separate world in the main frame. Store actual node references
// rather than re-resolving numeric positions after a DOM mutation.
function snapshot(find, limit) {
  const compact = s => String(s || "").replace(/\s+/g, " ").trim().slice(0, 500);
  const quote = s => compact(s).replaceAll('"', '”');
  const describe = el => {
    if (!el.isConnected || el.closest('[hidden],[inert],[aria-hidden="true"]') ||
        !el.getClientRects().length || getComputedStyle(el).visibility !== "visible") return;
    const tag = el.localName, kind = el.getAttribute("role");
    if (tag === "input" && !["text","search","checkbox","button","submit"].includes(el.type)) return;
    if (el.matches("input,textarea") && /pass|otp|one-time|cc-|card|secret|验证码|密码/i.test(
          [el.autocomplete, el.name, el.id, el.placeholder, el.ariaLabel].join(" "))) return;
    let role = "Text", value = "", selected = "";
    if (tag === "a") {
      if (!/^https?:\/\//i.test(el.href) || /["\r\n]/.test(el.href)) return;
      role = "Link"; value = el.href;
    } else if (kind === "tab") {
      role = "Tab"; selected = el.ariaSelected === "true" ? " (selected)" : "";
    } else if (el.type === "checkbox") {
      role = "CheckBox"; value = el.checked ? "1" : "0";
    } else if (tag === "button" || kind === "button" || ["button","submit"].includes(el.type)) {
      role = "Button";
    } else if (el.matches("input,textarea")) {
      role = tag === "textarea" ? "TextArea" : "TextField"; value = el.value;
    }
    const label = quote(el.getAttribute("aria-label") || el.labels?.[0]?.innerText ||
      el.innerText || el.title || el.placeholder || (role === "Button" && el.value) || el.name);
    if (!label) return;
    const line = role + ' "' + label + '"' + (value || role.startsWith("TextF") || role === "TextArea"
      ? ' = "' + (role === "Link" ? value : quote(value)) + '"' : "") + selected;
    return {line, label, role, el};
  };
  const rows = [
    {line:'Window "' + quote(document.title) + '"', label:quote(document.title)},
    {line:'TextField "Address" = "' + location.href + '"', label:"Address"}
  ];
  let cut = false;
  for (const el of document.querySelectorAll('a[href],button,input,textarea,[role="tab"],[role="button"],h1,h2,h3,p,td,th')) {
    const row = describe(el);
    if (!row || !row.line.toLowerCase().includes(find.toLowerCase())) continue;
    if (rows.length >= limit) { cut = true; break; }
    rows.push(row);
  }
  globalThis.halcyonView = {rows, describe, url:location.href};
  return {ok:true, elems:rows.map(r => r.line), labels:rows.map(r => r.label), cut, url:location.href};
}

function act(op, n, text) {
  const view = globalThis.halcyonView, row = view?.rows[n], el = row?.el;
  if (!el || location.href !== view.url || view.describe(el)?.line !== row.line ||
      el.matches(":disabled,[aria-disabled=true]")) return {ok:false, out:"stale"};
  if (op === "set" && ["TextField","TextArea"].includes(row.role) && !el.readOnly) {
    el.value = text;
    el.dispatchEvent(new Event("input", {bubbles:true}));
    el.dispatchEvent(new Event("change", {bubbles:true}));
  } else if (op === "press" && ["Button","CheckBox","Link","Tab"].includes(row.role)) {
    el.click();
  } else return {ok:false, out:"Unsupported DOM action"};
  return {ok:true, out:"dispatched"};
}

async function request(q) {
  if (!socket) await connect();
  const scan = q.op === "look";
  if (scan) {
    const {frameTree:{frame}} = await call("Page.getFrameTree");
    if (!/^https?:\/\//i.test(frame.url)) throw Error("Only HTTP(S) pages supported");
    context = (await call("Page.createIsolatedWorld",
      {frameId:frame.id, worldName:"HalcyonDOM"})).executionContextId;
  } else if (!context || !["press","set"].includes(q.op)) throw Error("Unsupported DOM operation");
  const args = scan ? [q.find || "", 400] : [q.op, q.n, q.text || ""];
  const result = await call("Runtime.callFunctionOn", {
    executionContextId:context, functionDeclaration:(scan ? snapshot : act).toString(),
    arguments:args.map(value => ({value})), returnByValue:true
  });
  return result.result.value;
}

for await (const line of createInterface({input:process.stdin})) {
  try { console.log(JSON.stringify(await request(JSON.parse(line)))); }
  catch (e) { console.log(JSON.stringify({ok:false, out:e.message || "CDP failed"})); }
}
socket?.close();
