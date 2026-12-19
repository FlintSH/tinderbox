// The panel's live path without a browser: a small stand-in for the DOM, T3's
// transcript read as a stub, and mocked timers.
import assert from "node:assert/strict";
import { mock, test } from "node:test";
import { summarize } from "./activity.mjs";

class Text {
  constructor(text) {
    this.textContent = String(text);
    this.parent = null;
  }
}

class Element {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.nodes = [];
    this.parent = null;
    this.attrs = new Map();
    this.style = {};
    const names = new Set();
    this.classList = {
      add: (name) => names.add(name),
      remove: (name) => names.delete(name),
      contains: (name) => names.has(name),
    };
    this.names = names;
  }
  get className() {
    return [...this.names].join(" ");
  }
  set className(value) {
    this.names.clear();
    for (const name of String(value).split(/\s+/)) if (name) this.names.add(name);
  }
  setAttribute(name, value) {
    if (name === "class") this.className = value;
    else this.attrs.set(name, String(value));
  }
  getAttribute(name) {
    return name === "class" ? this.className : (this.attrs.get(name) ?? null);
  }
  get dataset() {
    const out = {};
    for (const [key, value] of this.attrs) if (key.startsWith("data-")) out[key.slice(5)] = value;
    return out;
  }
  get id() {
    return this.getAttribute("id");
  }
  get children() {
    return this.nodes.filter((node) => node instanceof Element);
  }
  get firstElementChild() {
    return this.children[0] ?? null;
  }
  sibling(step) {
    if (!this.parent) return null;
    const list = this.parent.children;
    return list[list.indexOf(this) + step] ?? null;
  }
  get nextElementSibling() {
    return this.sibling(1);
  }
  get previousElementSibling() {
    return this.sibling(-1);
  }
  get textContent() {
    return this.nodes.map((node) => node.textContent).join("");
  }
  set textContent(value) {
    for (const node of this.nodes) node.parent = null;
    this.nodes = [new Text(value)];
  }
  set innerHTML(_) {}
  append(...nodes) {
    for (const node of nodes) this.insertBefore(typeof node === "string" ? new Text(node) : node, null);
  }
  insertBefore(node, ref) {
    node.parent?.nodes.splice(node.parent.nodes.indexOf(node), 1);
    node.parent = this;
    const at = ref ? this.nodes.indexOf(ref) : -1;
    if (at < 0) this.nodes.push(node);
    else this.nodes.splice(at, 0, node);
    return node;
  }
  remove() {
    if (!this.parent) return;
    this.parent.nodes.splice(this.parent.nodes.indexOf(this), 1);
    this.parent = null;
  }
  replaceWith(node) {
    const parent = this.parent;
    if (!parent) return;
    parent.insertBefore(node, this);
    this.remove();
  }
  cloneNode() {
    const copy = new Element(this.tagName);
    for (const [key, value] of this.attrs) copy.attrs.set(key, value);
    return copy;
  }
  all() {
    return this.children.flatMap((child) => [child, ...child.all()]);
  }
  querySelectorAll(selector) {
    if (selector === "[data-id]") return this.all().filter((node) => node.attrs.has("data-id"));
    return this.all().filter((node) => node.tagName === selector.toUpperCase());
  }
  querySelector(selector) {
    if (selector.startsWith("#")) return this.all().find((node) => node.id === selector.slice(1)) ?? null;
    return this.querySelectorAll(selector)[0] ?? null;
  }
  matches(selector) {
    return selector.startsWith(".") && this.names.has(selector.slice(1));
  }
  closest() {
    return null;
  }
  addEventListener() {}
  focus() {}
  scrollBy() {}
  getBoundingClientRect() {
    return { top: 0, bottom: 0, left: 0, right: 0 };
  }
  get isConnected() {
    return false;
  }
}

class HTMLElement extends Element {
  constructor() {
    super("tinderbox-panel");
    this.hidden = false;
    this.connected = false;
  }
  attachShadow() {
    this.shadowRoot = new Element("#shadow");
    this.shadowRoot.activeElement = null;
    return this.shadowRoot;
  }
  get isConnected() {
    return this.connected;
  }
}

let Panel = null;
Object.assign(globalThis, {
  HTMLElement,
  addEventListener() {},
  matchMedia: () => ({ matches: true }),
  document: {
    hidden: false,
    createElement: (tag) => new Element(tag),
    createElementNS: (_, tag) => new Element(tag),
    createTextNode: (text) => new Text(text),
    addEventListener() {},
  },
  customElements: {
    define(_, cls) {
      Panel = cls;
    },
  },
});
const warnings = [];
console.warn = (...args) => warnings.push(args);

await import("./sidebar.mjs");
// Without IndexedDB the store settles at once and threads are read when opened.
for (let i = 0; i < 5; i++) await new Promise((done) => setImmediate(done));

mock.timers.enable({ apis: ["setTimeout", "Date"], now: Date.parse("2026-12-19T12:00:00Z") });

// Let promises settle, then move the clock on, a little at a time.
async function settle() {
  for (let i = 0; i < 8; i++) await new Promise((done) => setImmediate(done));
}
async function wait(ms, step = 100) {
  await settle();
  for (let left = ms; left > 0; left -= step) {
    mock.timers.tick(Math.min(step, left));
    await settle();
  }
}

let unique = 0;
const ENV = "env-local";
const fresh = (name) => `${name}-${++unique}`;

// Items as T3 records them.
function lookup(id, threadId) {
  return {
    id,
    threadId,
    type: "command_execution",
    status: "completed",
    input: "tb learn list",
    exitCode: 0,
    output: JSON.stringify([{ key: "plain-words", active: true, rule: "Write plainly.", scope: "global" }], null, 2),
  };
}
function chat(id, threadId) {
  return { id, threadId, type: "assistant_message", status: "completed", text: "ok" };
}
function subagent(id, threadId, child, status = "completed") {
  return {
    id,
    threadId,
    type: "subagent",
    status,
    title: "Helper",
    childThreadId: child,
    updatedAt: "2026-12-19T11:00:00.000Z",
  };
}
const success = (threadId, items) => ({
  _tag: "Success",
  value: { threadId, items: items.map((item, position) => ({ position, visibility: "local", item })) },
});
const failure = (error) => ({ _tag: "Failure", cause: { reasons: [{ _tag: "Fail", error }] } });
const offline = () => failure({ _tag: "EnvironmentRpcUnavailableError", message: "The source environment is not connected." });
const missing = () => failure({ _tag: "EnvironmentResourceNotFoundError", code: "not_found", reason: "thread_not_found" });

// A transcript read that answers from a table of threads, counting calls.
function transport(answers) {
  const calls = [];
  const load = (target) => {
    const id = target.input.threadId;
    calls.push(id);
    const answer = answers[id];
    const next = typeof answer === "function" ? answer(calls.filter((call) => call === id).length) : answer;
    return Promise.resolve(next ?? missing());
  };
  return { load, calls };
}

function panel() {
  const node = new Panel();
  node.connected = true;
  node.connectedCallback();
  return node;
}
const notes = (node) => node.notes.children.map((line) => line.textContent);
const visible = (node) => !node.hidden;

test("a read that answers after a thread switch draws nothing into the new thread", async () => {
  const a = fresh("a");
  const b = fresh("b");
  let answerA;
  const { load, calls } = transport({
    [a]: () => new Promise((done) => (answerA = done)),
    [b]: success(b, [chat("b1", b)]),
  });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: a }, [], load);
  await settle();
  assert.deepEqual(calls, [a]);
  node.bindThread({ environmentId: ENV, threadId: b }, [chat("b1", b)], load);
  await settle();
  assert.equal(node.thread, b);
  assert.equal(node.hidden, true);

  answerA(success(a, [lookup("a1", a)]));
  await settle();
  assert.equal(node.thread, b);
  assert.equal(node.hidden, true, "A's activity must not show in B");
  assert.equal(node.rec.sum.lookups, 0);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("the same thread id in another environment is another thread", async () => {
  const id = fresh("t");
  const { load, calls } = transport({ [id]: success(id, [lookup("x1", id)]) });
  const node = panel();
  node.bindThread({ environmentId: "env-one", threadId: id }, [lookup("x1", id)], load);
  await settle();
  assert.equal(visible(node), true);
  const first = node.rec;
  node.bindThread({ environmentId: "env-two", threadId: id }, [], load);
  await settle();
  assert.notEqual(node.rec, first);
  assert.equal(calls.length, 2);
  node.leave();
});

test("a whole read that fails once is tried again without a warning", async () => {
  const id = fresh("t");
  const items = [lookup("l1", id), chat("m1", id)];
  const { load, calls } = transport({ [id]: (n) => (n === 1 ? offline() : success(id, items)) });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: id }, items, load);
  await settle();
  assert.equal(calls.length, 1);
  assert.equal(visible(node), true);
  assert.deepEqual(notes(node), [], "one failure is not worth a warning");
  await wait(3_000);
  assert.equal(calls.length, 2);
  assert.equal(node.rec.whole, true);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("older activity is reported missing only once reads keep failing", async () => {
  const id = fresh("t");
  const items = [lookup("l1", id)];
  const { load, calls } = transport({ [id]: () => offline() });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: id }, items, load);
  await wait(3_000);
  assert.equal(calls.length, 2);
  assert.deepEqual(notes(node), ["Older activity may be missing."]);
  // Backing off: no new read within the next ten seconds.
  await wait(10_000);
  assert.equal(calls.length, 2);
  node.leave();
});

test("a thread that is not there yet has no older activity to miss", async () => {
  const id = fresh("t");
  const { load } = transport({ [id]: () => missing() });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: id }, [lookup("l1", id)], load);
  await wait(25_000);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("items updated in place are not a hole and send no read", async () => {
  const id = fresh("t");
  const items = [lookup("l1", id), chat("m1", id)];
  const { load, calls } = transport({ [id]: success(id, items) });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: id }, items, load);
  await settle();
  assert.equal(calls.length, 1);
  // T3 hands over new objects for the same items, one of them changed.
  const again = items.map((item) => ({ ...item }));
  again[1].text = "edited";
  node.bindThread({ environmentId: ENV, threadId: id }, again, load);
  node.bindThread({ environmentId: ENV, threadId: id }, [...again, chat("m2", id)], load);
  await wait(5_000);
  assert.equal(calls.length, 1);
  assert.equal(node.rec.whole, true);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("a rollback is read again, and warns of nothing once read", async () => {
  const id = fresh("t");
  const items = [lookup("l1", id), chat("m1", id), chat("m2", id)];
  const kept = items.slice(0, 2);
  const { load, calls } = transport({ [id]: (n) => success(id, n === 1 ? items : kept) });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: id }, items, load);
  await settle();
  node.bindThread({ environmentId: ENV, threadId: id }, kept, load);
  // Read again, though not more than once a second.
  await settle();
  assert.equal(calls.length, 1);
  await wait(1_000);
  assert.equal(calls.length, 2);
  assert.equal(node.rec.whole, true);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("a subagent that fails to read once is retried and not reported", async () => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child)];
  const { load, calls } = transport({
    [parent]: success(parent, items),
    [child]: (n) => (n === 1 ? offline() : success(child, [lookup("cl", child)])),
  });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(200);
  assert.equal(calls.filter((id) => id === child).length, 1);
  assert.deepEqual(notes(node), []);
  await wait(3_500);
  assert.equal(calls.filter((id) => id === child).length, 2);
  assert.deepEqual(notes(node), []);
  assert.equal(node.lineage().nodes[0].entry.whole, true);
  node.leave();
});

test("a subagent that keeps failing is reported, then cleared when it reads", async () => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child)];
  const { load, calls } = transport({
    [parent]: success(parent, items),
    [child]: (n) => (n <= 2 ? offline() : success(child, [lookup("cl", child)])),
  });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(3_500);
  assert.equal(calls.filter((id) => id === child).length, 2);
  assert.deepEqual(notes(node), ["1 subagent couldn't be read."]);
  // Retried on its own, with nothing else happening in the thread.
  await wait(21_000);
  assert.equal(calls.filter((id) => id === child).length, 3);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("a deleted subagent thread is not reported or read again", async () => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child)];
  const { load, calls } = transport({ [parent]: success(parent, items), [child]: () => missing() });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(60_000);
  assert.equal(calls.filter((id) => id === child).length, 1);
  assert.deepEqual(notes(node), []);
  node.leave();
});

// A subagent's tb decision read before its result was: a command and output
// the parser counts as an unread change, whichever this version counts, and
// the same command once its result is in.
function decision(child) {
  const inputs = [
    "tb decision preference:plain-words --changed copy --from a --to b",
    'tb decision "$SOURCE" --changed copy --from a --to b',
  ];
  const outputs = ["", "Done.", '[{"source": "preference:plain-words",'];
  const early = inputs
    .flatMap((input) => outputs.map((output) => ({ input, output })))
    .map(({ input, output }) => ({
      id: "d1",
      threadId: child,
      type: "command_execution",
      status: "completed",
      input,
      exitCode: 0,
      output,
    }))
    .find((item) => summarize([item], new Set()).unread.changes > 0);
  if (!early) return null;
  const late = {
    ...early,
    input: inputs[0],
    output: JSON.stringify(
      [{ source: "preference:plain-words", action: "changed", target: "copy", from: "a", to: "b" }],
      null,
      2,
    ),
  };
  return { early, late };
}

test("a settled subagent whose writes were unaccounted for is read again", async (t) => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child)];
  const found = decision(child);
  if (!found) return t.skip("this parser counts none of these as an unread change");
  const { early, late } = found;
  const { load, calls } = transport({
    [parent]: success(parent, items),
    [child]: (n) => success(child, [n === 1 ? early : late]),
  });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(200);
  assert.deepEqual(notes(node), ["1 change couldn't be read."]);
  await wait(10_500);
  assert.equal(calls.filter((id) => id === child).length, 2);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("reading again for unaccounted writes stops when those reads fail", async (t) => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child)];
  const found = decision(child);
  if (!found) return t.skip("this parser counts none of these as an unread change");
  const { load, calls } = transport({
    [parent]: success(parent, items),
    // Read once, then its machine goes away for good.
    [child]: (n) => (n === 1 ? success(child, [found.early]) : offline()),
  });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(200);
  await wait(4 * 60 * 60_000, 1_000);
  // The first read and one try for each recheck, then no more.
  assert.equal(calls.filter((id) => id === child).length, 4);
  // What was read stays, with what it could not account for.
  assert.deepEqual(notes(node), ["1 change couldn't be read."]);
  node.leave();
});

test("two panels reading one subagent count its rechecks once", async (t) => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child)];
  const found = decision(child);
  if (!found) return t.skip("this parser counts none of these as an unread change");
  const { load, calls } = transport({
    [parent]: success(parent, items),
    [child]: (n) => success(child, [n === 1 ? found.early : found.late]),
  });
  const rail = panel();
  const popover = panel();
  rail.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  popover.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(200);
  assert.equal(calls.filter((id) => id === child).length, 1);
  assert.deepEqual(notes(rail), ["1 change couldn't be read."]);
  assert.deepEqual(notes(popover), ["1 change couldn't be read."]);
  // The first recheck is ten seconds on, whichever panel makes it.
  await wait(10_500);
  assert.equal(calls.filter((id) => id === child).length, 2);
  assert.deepEqual(notes(rail), []);
  assert.deepEqual(notes(popover), []);
  rail.leave();
  popover.leave();
});

test("a running subagent whose thread is not there yet is not reported", async () => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child, "running")];
  const { load, calls } = transport({ [parent]: success(parent, items), [child]: () => missing() });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(30_000);
  // Still looked for while it runs.
  assert.ok(calls.filter((id) => id === child).length >= 2);
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("a tb command that runs and finishes sends no read and never hides the panel", async () => {
  const id = fresh("t");
  const first = [lookup("l1", id), chat("m1", id)];
  const { load, calls } = transport({ [id]: success(id, first) });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: id }, first, load);
  await settle();
  assert.equal(calls.length, 1);
  assert.equal(visible(node), true);
  const flips = [];
  let hidden = node.hidden;
  Object.defineProperty(node, "hidden", {
    get: () => hidden,
    set: (value) => {
      if (value !== hidden) flips.push(value);
      hidden = value;
    },
  });
  const running = { ...lookup("l2", id), status: "inProgress", output: "", exitCode: undefined };
  node.bindThread({ environmentId: ENV, threadId: id }, [...first, running], load);
  await wait(2_000);
  const done = lookup("l2", id);
  node.bindThread({ environmentId: ENV, threadId: id }, [...first, done], load);
  await wait(2_000);
  node.bindThread({ environmentId: ENV, threadId: id }, [...first, done, chat("m2", id)], load);
  await wait(70_000);
  assert.equal(calls.length, 1, "no whole read");
  assert.deepEqual(flips, [], "never hidden and shown again");
  assert.deepEqual(notes(node), []);
  node.leave();
});

test("two panels on one thread share one read", async () => {
  const id = fresh("t");
  const items = [lookup("l1", id)];
  const { load, calls } = transport({ [id]: success(id, items) });
  const rail = panel();
  const popover = panel();
  rail.bindThread({ environmentId: ENV, threadId: id }, items, load);
  popover.bindThread({ environmentId: ENV, threadId: id }, items, load);
  await settle();
  assert.equal(calls.length, 1);
  assert.equal(rail.rec.whole, true);
  assert.equal(popover.rec.whole, true);
  rail.leave();
  popover.leave();
});

test("a fault while taking in items never reaches T3", async () => {
  const id = fresh("t");
  const { load } = transport({ [id]: success(id, []) });
  const node = panel();
  const broken = [
    {
      get threadId() {
        throw Error("bad item");
      },
    },
  ];
  assert.doesNotThrow(() => node.bindThread({ environmentId: ENV, threadId: id }, [], load));
  assert.doesNotThrow(() => node.bindThread({ environmentId: ENV, threadId: id }, broken, load));
  assert.doesNotThrow(() => node.bindThread(null, null, load));
  await settle();
  node.leave();
});

test("leaving a thread clears every timer", async () => {
  const parent = fresh("p");
  const child = fresh("c");
  const items = [lookup("l1", parent), subagent("s1", parent, child, "running")];
  const { load, calls } = transport({
    [parent]: () => offline(),
    [child]: success(child, [lookup("cl", child)]),
  });
  const node = panel();
  node.bindThread({ environmentId: ENV, threadId: parent }, items, load);
  await wait(500);
  const before = calls.length;
  node.connected = false;
  node.disconnectedCallback();
  await wait(5 * 60_000);
  assert.equal(calls.length, before);
});
