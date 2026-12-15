(function exposeSimulator() {
  "use strict";

  const NODES = [
    { id: "S", role: "Source", desktop: [91, 169], mobile: [48, 184] },
    { id: "A", role: "Relay", desktop: [311, 73], mobile: [145, 68] },
    { id: "B", role: "Relay", desktop: [550, 73], mobile: [300, 68] },
    { id: "C", role: "Relay", desktop: [244, 269], mobile: [116, 287] },
    { id: "D", role: "Relay", desktop: [444, 287], mobile: [222, 318] },
    { id: "E", role: "Relay", desktop: [648, 269], mobile: [327, 287] },
    { id: "T", role: "Destination", desktop: [808, 169], mobile: [395, 184] },
  ];
  const NODE_IDS = NODES.map(({ id }) => id);
  const linkId = (a, b) => [a, b].sort().join("-");
  const LINKS = [
    ["S", "A", .99], ["A", "B", .99], ["B", "T", .99],
    ["S", "C", .99], ["C", "D", .99], ["D", "E", .99],
    ["E", "T", .99], ["A", "D", .63], ["B", "E", .71],
  ].map(([a, b, probability]) => ({ id: linkId(a, b), a, b, probability }));
  const ADJACENCY = Object.fromEntries(NODE_IDS.map(id => [
    id, LINKS.filter(({ a, b }) => a === id || b === id),
  ]));
  const SCENARIOS = {
    healthy: { name: "Healthy mesh", event: "All links and relays restored" },
    relay: { name: "Relay failure", event: "Relay B went offline" },
    weak: { name: "Weak link", event: "B–T weakened to 38% delivery per attempt" },
    partition: { name: "Partition", event: "Both links out of S were cut" },
  };
  const METRICS = { etx: "Link cost (ETX)", hops: "Hop count" };
  const TICK_SECONDS = .1;
  const HELLO_PERIOD = 2;
  const NEIGHBOR_TIMEOUT = 6;
  const UPDATE_PERIOD = 14;
  const HISTORY_SIZE = 24;
  const WEAK_PROBABILITY = .38;
  const DEFAULT_SEED = 61728;
  const SOURCE = "S";
  const DESTINATION = "T";
  const peerOf = (link, id) => link.a === id ? link.b : link.a;
  const routeText = path => path ? path.join(" → ") : "No route";
  const timeText = ticks => (ticks * TICK_SECONDS).toFixed(1) + " s";
  const noRoute = () => ({ path: null, cost: Infinity });

  function shortestRoute(source, graph, metric) {
    const distance = Object.fromEntries(NODE_IDS.map(id => [id, Infinity]));
    const parent = {};
    const remaining = new Set(NODE_IDS);
    distance[source] = 0;

    while (remaining.size) {
      const here = [...remaining].reduce((best, id) => distance[id] < distance[best] ? id : best);
      if (!Number.isFinite(distance[here])) break;
      if (here === DESTINATION) {
        const path = [here];
        while (path[0] !== source) path.unshift(parent[path[0]]);
        return { path, cost: distance[here] };
      }

      remaining.delete(here);
      for (const [peer, probability] of graph.get(here) || []) {
        const reverse = graph.get(peer)?.get(here);
        if (!remaining.has(peer) || reverse === undefined) continue;
        const weight = metric === "hops" ? 1 : 1 / Math.min(probability, reverse);
        const candidate = distance[here] + weight;
        if (candidate + 1e-9 < distance[peer]) {
          distance[peer] = candidate;
          parent[peer] = here;
        }
      }
    }

    return noRoute();
  }

  class MeshSimulation {
    constructor({ seed = DEFAULT_SEED } = {}) {
      this.initialSeed = seed >>> 0;
      this.reset();
    }

    reset() {
      this.tick = 0;
      this.seed = this.initialSeed;
      this.scenario = "healthy";
      this.metric = "etx";
      this.exchange = [];
      this.inFlight = [];
      this.history = [];
      this.events = [];
      this.stats = { sent: 0, delivered: 0, dropped: 0 };
      this.change = null;
      this.lastConvergence = null;

      // The lab opens with a fully discovered mesh so the first packet has a route.
      const graph = this.physicalGraph();
      const advertisements = new Map(NODE_IDS.map(id => [
        id, { origin: id, serial: 1, neighbors: graph.get(id) },
      ]));
      this.routers = new Map(NODE_IDS.map(id => {
        const neighbors = new Map(graph.get(id));
        const heard = new Map([...neighbors].map(([peer, probability]) => [
          peer, { tick: 0, probability },
        ]));
        return [id, { serial: 1, neighbors, heard, database: new Map(advertisements) }];
      }));

      this.recalculateRoutes();
      this.note("Mesh ready", "Topology loaded");
    }

    get sourceRoute() {
      return this.routers.get(SOURCE).route;
    }

    get state() {
      if (this.change) return "converging";
      return this.sourceRoute.path ? "stable" : "partitioned";
    }

    isOnline(id) {
      return this.scenario !== "relay" || id !== "B";
    }

    isUp(link) {
      const { a, b } = link;
      if (!this.isOnline(a) || !this.isOnline(b)) return false;
      return this.scenario !== "partition" || (a !== SOURCE && b !== SOURCE);
    }

    linkProbability(link) {
      if (this.scenario === "weak" && link.id === "B-T") return WEAK_PROBABILITY;
      return link.probability;
    }

    physicalGraph() {
      return new Map(NODE_IDS.map(id => {
        const neighbors = ADJACENCY[id].filter(link => this.isUp(link)).map(link => [
          peerOf(link, id), this.linkProbability(link),
        ]);
        return [id, new Map(neighbors)];
      }));
    }

    setScenario(scenario) {
      if (!Object.hasOwn(SCENARIOS, scenario)) throw new RangeError("Unknown scenario");
      if (this.scenario === scenario) return false;
      this.scenario = scenario;
      this.change = { tick: this.tick };
      this.lastConvergence = null;
      this.note(SCENARIOS[scenario].event, "Topology changed", scenario === "healthy" ? "info" : "warning");
      return true;
    }

    setMetric(metric) {
      if (!Object.hasOwn(METRICS, metric)) throw new RangeError("Unknown routing metric");
      if (this.metric === metric) return false;
      this.metric = metric;
      const previous = routeText(this.sourceRoute.path);
      this.recalculateRoutes();
      this.note(METRICS[metric] + " selected", "Routing metric");
      this.noteRouteChange(previous);
      return true;
    }

    inspect(id) {
      const router = this.routers.get(id);
      return {
        online: this.isOnline(id),
        neighbors: [...router.neighbors.keys()].sort(),
        route: router.route,
      };
    }

    note(message, category, tone = "info") {
      this.events.unshift({ tick: this.tick, message, category, tone });
      if (this.events.length > 32) this.events.pop();
    }

    recalculateRoutes() {
      for (const [id, router] of this.routers) {
        const reportedGraph = new Map([...router.database].map(([origin, update]) => [
          origin, update.neighbors,
        ]));
        router.route = this.isOnline(id) ? shortestRoute(id, reportedGraph, this.metric) : noRoute();
      }
    }

    sendUpdate(from, update, ingress) {
      for (const link of ADJACENCY[from]) {
        const to = peerOf(link, from);
        if (to !== ingress && this.isUp(link)) {
          this.exchange.push({ type: "update", from, to, link, update });
        }
      }
    }

    moveControlPlane() {
      const arriving = this.exchange;
      this.exchange = [];

      for (const message of arriving) {
        if (!this.isUp(message.link)) continue;
        const router = this.routers.get(message.to);
        if (message.type === "hello") {
          router.heard.set(message.from, { tick: this.tick, probability: message.probability });
          continue;
        }

        const update = message.update;
        const knownSerial = router.database.get(update.origin)?.serial ?? 0;
        if (knownSerial < update.serial) {
          router.database.set(update.origin, update);
          this.sendUpdate(message.to, update, message.from);
        }
      }

      for (const [index, id] of NODE_IDS.entries()) {
        if (!this.isOnline(id)) continue;
        const router = this.routers.get(id);
        let changed = false;

        for (const [peer, observation] of router.heard) {
          if (this.tick - observation.tick >= NEIGHBOR_TIMEOUT) {
            router.heard.delete(peer);
            router.neighbors.delete(peer);
            this.note(id + " timed out neighbor " + peer, "Missed HELLOs", "warning");
            changed = true;
          } else if (router.neighbors.get(peer) !== observation.probability) {
            if (!router.neighbors.has(peer)) this.note(id + " discovered neighbor " + peer, "HELLO received");
            router.neighbors.set(peer, observation.probability);
            changed = true;
          }
        }

        if (changed || (this.tick + index) % UPDATE_PERIOD === 0) {
          const update = { origin: id, serial: ++router.serial, neighbors: new Map(router.neighbors) };
          router.database.set(id, update);
          this.sendUpdate(id, update);
        }

        if ((this.tick + index) % HELLO_PERIOD === 0) {
          for (const link of ADJACENCY[id].filter(edge => this.isUp(edge))) {
            this.exchange.push({
              type: "hello", from: id, to: peerOf(link, id), link, probability: this.linkProbability(link),
            });
          }
        }
      }
    }

    nextRandom() {
      this.seed = (Math.imul(1664525, this.seed) + 1013904223) >>> 0;
      return this.seed / 4294967296;
    }

    finishPacket(packet, state, detail) {
      packet.state = state;
      packet.detail = detail;
      packet.finished = this.tick;
      this.stats[state]++;
    }

    forward(packet) {
      const from = packet.path.at(-1);
      const to = this.routers.get(from).route.path?.[1];
      if (!to) return this.finishPacket(packet, "dropped", "No next hop at " + from);
      if (packet.path.includes(to)) {
        return this.finishPacket(packet, "dropped", "Forwarding loop detected at " + from);
      }
      const link = ADJACENCY[from].find(edge => peerOf(edge, from) === to);
      if (!this.isUp(link)) {
        return this.finishPacket(packet, "dropped", "Link " + from + "–" + to + " is down");
      }
      packet.leg = { from, to, link };
    }

    moveDataPlane(send) {
      for (const packet of this.inFlight) {
        const { from, to, link } = packet.leg;
        if (!this.isUp(link) || this.nextRandom() >= this.linkProbability(link)) {
          this.finishPacket(packet, "dropped", "Transmission failed on " + from + "–" + to);
          continue;
        }
        packet.path.push(to);

        if (to === DESTINATION) {
          this.finishPacket(packet, "delivered", "Delivered in " + timeText(this.tick - packet.sent));
        } else {
          this.forward(packet);
        }
      }

      this.inFlight = this.inFlight.filter(packet => packet.state === "in-flight");
      if (!send || this.tick % 2 === 0) return;

      const packet = {
        id: ++this.stats.sent, sent: this.tick, path: [SOURCE], state: "in-flight", detail: "In transit",
      };
      this.history.push(packet);
      if (this.history.length > HISTORY_SIZE) this.history.shift();
      this.forward(packet);
      if (packet.state === "in-flight") this.inFlight.push(packet);
    }

    noteRouteChange(previous) {
      const next = routeText(this.sourceRoute.path);
      if (previous === next) return;
      if (this.sourceRoute.path) this.note(next, "Source route changed", "success");
      else this.note("S can no longer reach T", "No alternate path", "warning");
    }

    measureConvergence() {
      if (!this.change) return;
      const graph = this.physicalGraph();
      const settled = NODE_IDS.filter(id => this.isOnline(id)).every(id => {
        const expected = shortestRoute(id, graph, this.metric);
        const actual = this.routers.get(id).route;
        const sameCost = expected.cost === actual.cost || Math.abs(expected.cost - actual.cost) < 1e-9;
        return routeText(expected.path) === routeText(actual.path) && sameCost;
      });
      if (!settled) return;

      this.lastConvergence = this.tick - this.change.tick;
      this.change = null;
      const status = this.sourceRoute.path ? "Routes converged" : "Partition confirmed";
      this.note(status + " in " + timeText(this.lastConvergence), "Convergence", "success");
    }

    step({ send = true } = {}) {
      this.tick++;
      const previous = routeText(this.sourceRoute.path);
      this.moveControlPlane();
      this.recalculateRoutes();
      this.noteRouteChange(previous);
      this.measureConvergence();
      this.moveDataPlane(send);
    }
  }

  function compareMetrics(sampleSize = 200) {
    if (!Number.isInteger(sampleSize) || sampleSize < 1) throw new RangeError("Invalid packet count");
    return ["hops", "etx"].map(metric => {
      const simulation = new MeshSimulation();
      simulation.setMetric(metric);
      simulation.setScenario("weak");

      // Warm up the routing tables before sampling steady-state delivery.
      for (let tick = 0; tick < 40 && simulation.change; tick++) simulation.step({ send: false });
      if (simulation.change) throw new Error("Weak-link topology did not converge");
      const route = simulation.sourceRoute.path.slice();
      while (simulation.stats.sent < sampleSize) simulation.step();
      while (simulation.inFlight.length) simulation.step({ send: false });
      return { metric, route, ...simulation.stats };
    });
  }

  const api = { MeshSimulation, NODES, LINKS, SCENARIOS, METRICS, compareMetrics, timeText, routeText, linkId };
  if (typeof module === "object" && module.exports) module.exports = api;
  else globalThis.MeshLab = api;
})();
