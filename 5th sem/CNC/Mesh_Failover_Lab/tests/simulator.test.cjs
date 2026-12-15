const assert = require("node:assert/strict");
const test = require("node:test");
const { MeshSimulation, compareMetrics } = require("../src/simulator.js");

const originalPath = ["S", "A", "B", "T"];
const backupPath = ["S", "C", "D", "E", "T"];

function advance(lab, ticks, options) {
  for (let index = 0; index < ticks; index++) lab.step(options);
}

function assertPacketAccounting(lab) {
  const { sent, delivered, dropped } = lab.stats;
  assert.equal(sent, delivered + dropped + lab.inFlight.length);
}

test("opens with a valid three-hop route and forwards traffic", () => {
  const lab = new MeshSimulation();
  assert.deepEqual(lab.sourceRoute.path, originalPath);
  assert.deepEqual(lab.inspect("S").neighbors, ["A", "C"]);
  advance(lab, 24);
  assert.ok(lab.stats.delivered >= 9);
  assert.equal(lab.state, "stable");
  assertPacketAccounting(lab);
});

test("relay failure temporarily retains stale routes, drops packets, and reconverges", () => {
  const lab = new MeshSimulation();
  advance(lab, 24);
  const before = lab.stats.dropped;
  lab.setScenario("relay");
  assert.equal(lab.inspect("B").online, false);
  assert.equal(lab.state, "converging");
  assert.deepEqual(lab.sourceRoute.path, originalPath);
  advance(lab, 18);
  assert.deepEqual(lab.sourceRoute.path, backupPath);
  assert.equal(lab.state, "stable");
  assert.ok(lab.lastConvergence > 0 && lab.lastConvergence <= 10);
  assert.ok(lab.stats.dropped > before);
  assert.ok(lab.events.some(event => event.category === "Missed HELLOs"));
  assertPacketAccounting(lab);
});

test("the weak link changes ETX routing but preserves the hop-count route", () => {
  const lab = new MeshSimulation();
  lab.setScenario("weak");
  advance(lab, 18);
  assert.deepEqual(lab.sourceRoute.path, backupPath);
  assert.equal(lab.state, "stable");
  lab.setMetric("hops");
  assert.deepEqual(lab.sourceRoute.path, originalPath);
  assert.equal(lab.sourceRoute.cost, 3);
});

test("the partition isolates S and restoration rediscovers its neighbors", () => {
  const lab = new MeshSimulation();
  advance(lab, 24);
  lab.setScenario("partition");
  advance(lab, 16);
  assert.equal(lab.state, "partitioned");
  assert.equal(lab.sourceRoute.path, null);
  assert.deepEqual(lab.inspect("S").neighbors, []);
  assert.ok(lab.inspect("A").route.path);
  const delivered = lab.stats.delivered;
  advance(lab, 10);
  assert.equal(lab.stats.delivered, delivered);
  lab.setScenario("healthy");
  advance(lab, 24);
  assert.equal(lab.state, "stable");
  assert.deepEqual(lab.sourceRoute.path, originalPath);
  assert.ok(lab.stats.delivered > delivered);
  assertPacketAccounting(lab);
});

test("switching from a relay outage to a partition settles on the latest topology", () => {
  const lab = new MeshSimulation();
  lab.setScenario("relay");
  advance(lab, 2);
  lab.setScenario("partition");
  advance(lab, 24);
  assert.equal(lab.isOnline("B"), true);
  assert.equal(lab.state, "partitioned");
  lab.setScenario("healthy");
  advance(lab, 24);
  assert.equal(lab.state, "stable");
  assert.deepEqual(lab.sourceRoute.path, originalPath);
});

test("control messages can progress while data generation is disabled", () => {
  const lab = new MeshSimulation();
  lab.setScenario("relay");
  advance(lab, 18, { send: false });
  assert.equal(lab.stats.sent, 0);
  assert.deepEqual(lab.sourceRoute.path, backupPath);
});

test("benchmark samples exactly 200 completed packets for each metric", () => {
  const [hops, etx] = compareMetrics();
  assert.deepEqual(hops.route, originalPath);
  assert.deepEqual(etx.route, backupPath);
  for (const result of [hops, etx]) {
    assert.equal(result.sent, 200);
    assert.equal(result.delivered + result.dropped, 200);
  }
  assert.ok(hops.delivered < 110);
  assert.ok(etx.delivered > 180);
  assert.deepEqual(compareMetrics(), [hops, etx]);
});

test("reset restores the initial route, seed, and packet counters", () => {
  const lab = new MeshSimulation();
  advance(lab, 30);
  lab.setMetric("hops");
  lab.setScenario("weak");
  lab.reset();
  assert.deepEqual(lab.sourceRoute.path, originalPath);
  assert.equal(lab.metric, "etx");
  assert.equal(lab.scenario, "healthy");
  assert.equal(lab.tick, 0);
  assert.deepEqual(lab.stats, { sent: 0, delivered: 0, dropped: 0 });
  assert.equal(lab.history.length, 0);
});
