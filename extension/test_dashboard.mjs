import assert from "node:assert/strict";
import { bridgeLinkNotice, bridgeLinkState } from "./src/bridge_overlay.js";

const local = { service: { state: "ready" }, enforcement: "active", connections: [] };
const paired = { ...local, connections: [{ id: "test" }] };
const offline = { ...paired, service: { state: "offline" } };
assert.equal(bridgeLinkState(offline), "");
assert.equal(bridgeLinkState({ ...paired, enforcement: "not_installed" }), "");
assert.equal(bridgeLinkNotice(null, local), "overlay.linkWaiting");
assert.equal(bridgeLinkNotice(null, paired), "overlay.linkPaired");
assert.equal(bridgeLinkNotice(local, paired), "overlay.linkPaired");
assert.equal(bridgeLinkNotice(paired, { ...paired }), "");
assert.equal(bridgeLinkNotice(paired, offline), "");
assert.equal(bridgeLinkNotice(offline, paired, true), "overlay.linkRestored");
assert.equal(bridgeLinkNotice(paired, local), "overlay.linkWaiting");
import { HOST, getDashboard, decideApproval } from "./src/api.js";

const ports = [];
const timers = new Map();
const once = [];
function event() {
  const listeners = new Set();
  return {
    addListener: (fn) => listeners.add(fn),
    removeListener: (fn) => listeners.delete(fn),
    emit: (...args) => [...listeners].forEach((fn) => fn(...args)),
  };
}
function fire(ms) {
  const [fn] = [...timers].find(([, delay]) => delay === ms);
  timers.delete(fn);
  fn();
}
const runtime = {
  connectNative(host) {
    assert.equal(host, HOST);
    const port = {
      onMessage: event(), onDisconnect: event(), sent: [], closed: false,
      postMessage(msg) { this.sent.push(msg); },
      disconnect() { this.closed = true; },
      reply(value) { this.onMessage.emit({ v: 1, ok: true, data: value }); },
    };
    ports.push(port);
    return port;
  },
  sendNativeMessage(host, message, cb) {
    once.push(message);
    cb({ v: 1, ok: true, data: "ok" });
  },
};
const saved = { chrome: globalThis.chrome, setTimeout, clearTimeout };
try {
  globalThis.chrome = { runtime };
  globalThis.setTimeout = (fn, delay) => { timers.set(fn, delay); return fn; };
  globalThis.clearTimeout = (fn) => timers.delete(fn);
  const first = getDashboard("/app/A");
  ports[0].reply("A");
  assert.equal(await first, "A");
  const second = getDashboard("/app/B");
  assert.equal(ports.length, 1);
  const third = getDashboard("/app/C");
  assert.equal(ports.length, 2);
  assert.deepEqual(ports[0].sent.map((m) => m.chatPath), ["/app/A", "/app/B"]);
  ports[1].reply("C");
  ports[0].reply("B");
  assert.deepEqual(await Promise.all([second, third]), ["B", "C"]);
  assert.equal(ports[0].closed, true);
  const stalled = getDashboard();
  fire(6000);
  await assert.rejects(stalled, { code: "native_timeout" });
  assert.equal(ports[1].closed, true);
  const next = getDashboard();
  ports[1].reply("late");
  ports[2].onDisconnect.emit();
  await assert.rejects(next, { code: "native_disconnected" });
  const recovered = getDashboard();
  ports[3].reply("recovered");
  assert.equal(await recovered, "recovered");
  assert.equal(await decideApproval("test", "deny"), "ok");
  assert.deepEqual(once, [{ v: 1, op: "approvals.decide", id: "test", decision: "deny" }]);
  fire(15000);
  assert.equal(ports[3].closed, true);
  assert.equal(timers.size, 0);
  console.log("PASS dashboard reuse, chat isolation, late reply, timeout, disconnect, recovery, mutation separation, idle release");
} finally {
  Object.assign(globalThis, saved);
}
