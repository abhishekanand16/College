(function initializeLab() {
  "use strict";

  const {
    MeshSimulation, NODES, LINKS, SCENARIOS, METRICS, compareMetrics, timeText, routeText, linkId,
  } = globalThis.MeshLab;
  const simulation = new MeshSimulation();
  const element = id => document.getElementById(id);
  const SVG_NS = "http://www.w3.org/2000/svg";
  const STEP_DURATION = 275;
  const TRACE_LENGTH = 24;
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const narrowMap = matchMedia("(max-width: 650px)");
  const scenarioButtons = [...document.querySelectorAll("[data-scenario]")];
  const stateLabels = { stable: "Stable", converging: "Reconverging", partitioned: "Partitioned" };

  let selectedNode = "S";
  let selectedPacket = null;
  let hoveredPacket = null;
  let showControl = false;
  let presenting = false;
  let running = false;
  let resumeAfterDialog = false;
  let lastTickAt = performance.now();
  let previousEvent = null;
  let timer, animation;
  let positions = {};

  function write(id, value) {
    const node = element(id);
    if (node.textContent !== value) node.textContent = value;
  }

  function attributes(target, values) {
    for (const [name, value] of Object.entries(values)) target.setAttribute(name, value);
    return target;
  }

  function svg(tag, values, parent, content = "") {
    const child = attributes(document.createElementNS(SVG_NS, tag), values);
    if (content) child.textContent = content;
    parent.append(child);
    return child;
  }

  function html(tag, className, text = "") {
    const child = document.createElement(tag);
    if (className) child.className = className;
    child.textContent = text;
    return child;
  }

  const linkLayer = element("link-layer");
  const linkViews = LINKS.map(link => {
    const line = svg("line", { class: "map-link" }, linkLayer);
    const tooltip = svg("title", {}, line);
    return { link, line, tooltip };
  });
  const labelLayer = element("label-layer");
  const weakLabel = svg("text", { class: "map-weak-label" }, labelLayer, "38% success");
  const breakSymbols = LINKS.map(() => {
    const group = svg("g", {}, labelLayer);
    svg("circle", { r: 9, fill: "#172420" }, group);
    svg("path", { d: "M-4-4 4 4 M4-4-4 4", class: "link-break" }, group);
    return group;
  });

  const nodeViews = NODES.map(node => {
    const endpoint = node.role !== "Relay";
    const group = svg("g", {
      class: "map-node", role: "button", tabindex: 0, "aria-pressed": false,
    }, element("node-layer"));
    svg("circle", { r: 34, class: "node-hit" }, group);
    svg("circle", { r: 32, class: "node-ring" }, group);
    if (endpoint) {
      svg("rect", { x: -24, y: -24, width: 48, height: 48, rx: 12, class: "node-body" }, group);
    } else {
      svg("circle", { r: 23, class: "node-body" }, group);
    }
    svg("text", { class: "node-letter" }, group, node.id);
    const caption = svg("text", { class: "node-caption", y: 49 }, group, endpoint ? node.role : "");
    const select = () => {
      selectedNode = node.id;
      renderMap();
      renderInspector();
    };
    group.addEventListener("click", select);
    group.addEventListener("keydown", event => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      select();
    });
    return { node, group, caption };
  });

  const packetDots = [];
  const controlDots = [];

  function layoutMap() {
    const compact = narrowMap.matches;
    element("map").setAttribute("viewBox", compact ? "0 0 443 379" : "0 0 900 354");
    positions = Object.fromEntries(NODES.map(node => [node.id, node[compact ? "mobile" : "desktop"]]));

    for (const [index, { link, line }] of linkViews.entries()) {
      const [x1, y1] = positions[link.a], [x2, y2] = positions[link.b];
      attributes(line, { x1, y1, x2, y2 });
      const middleX = (x1 + x2) / 2;
      const middleY = (y1 + y2) / 2;
      breakSymbols[index].setAttribute("transform", "translate(" + middleX + " " + middleY + ")");
      if (link.id === "B-T") attributes(weakLabel, { x: middleX + 8, y: middleY - 18 });
    }
    for (const { node, group } of nodeViews) {
      const [x, y] = positions[node.id];
      group.setAttribute("transform", "translate(" + x + " " + y + ")");
    }
    drawMotion();
  }

  function renderMap() {
    const path = simulation.sourceRoute.path || [];
    const activeLinks = new Set(path.slice(1).map((id, index) => linkId(id, path[index])));

    for (const [index, { link, line, tooltip }] of linkViews.entries()) {
      const up = simulation.isUp(link);
      const probability = simulation.linkProbability(link);
      const weak = link.id === "B-T" && simulation.scenario === "weak";
      const selected = up && activeLinks.has(link.id);
      line.setAttribute("class", ["map-link", selected && "selected", weak && "weak", !up && "down"].filter(Boolean).join(" "));
      tooltip.textContent = link.a + "–" + link.b + (up ? " · " + Math.round(probability * 100) + "% per-hop success" : " · Link down");
      breakSymbols[index].style.display = up ? "none" : "";
    }
    weakLabel.style.display = simulation.scenario === "weak" ? "" : "none";

    let online = 0;
    for (const { node, group, caption } of nodeViews) {
      const available = simulation.isOnline(node.id);
      if (available) online++;
      group.classList.toggle("on-route", available && path.includes(node.id));
      group.classList.toggle("offline", !available);
      group.setAttribute("aria-pressed", String(selectedNode === node.id));
      group.setAttribute("aria-label", "Inspect node " + node.id + ", " + (available ? node.role : "offline"));
      caption.textContent = available ? (node.role === "Relay" ? "" : node.role) : "Offline";
    }
    write("online-count", online + " of " + NODES.length + " nodes online");
  }

  function drawDots(views, moves, layer, style, fraction) {
    const isData = style === "packet-dot";
    while (views.length < moves.length) {
      const shape = isData
        ? svg("circle", { r: 5.5, class: style }, layer)
        : svg("rect", { x: -2.5, y: -2.5, width: 5, height: 5, class: style }, layer);
      views.push(shape);
    }
    for (const [index, dot] of views.entries()) {
      const move = moves[index];
      dot.style.display = move ? "" : "none";
      if (!move) continue;
      const [x1, y1] = positions[move.from], [x2, y2] = positions[move.to];
      const x = x1 + (x2 - x1) * fraction;
      const y = y1 + (y2 - y1) * fraction;
      if (isData) attributes(dot, { cx: x, cy: y });
      else dot.setAttribute("transform", "translate(" + x + " " + y + ") rotate(45)");
    }
  }

  function drawMotion(now = performance.now()) {
    const fraction = !running || reducedMotion.matches
      ? .52
      : Math.min(1, Math.max(0, (now - lastTickAt) / STEP_DURATION));
    const data = simulation.inFlight.map(packet => packet.leg);
    drawDots(packetDots, data, element("packet-layer"), "packet-dot", fraction);

    const uniqueControlLinks = new Map();
    if (showControl) {
      for (const message of simulation.exchange) {
        uniqueControlLinks.set(message.from + ":" + message.to, message);
      }
    }
    drawDots(controlDots, [...uniqueControlLinks.values()], element("control-layer"), "control-dot", fraction);
  }

  const trace = element("trace");
  const traceButtons = Array.from({ length: TRACE_LENGTH }, () => {
    const button = html("button", "");
    button.type = "button";
    button.disabled = true;
    button.addEventListener("click", () => {
      selectedPacket = Number(button.dataset.packet);
      renderTrace();
    });
    button.addEventListener("pointerenter", () => {
      hoveredPacket = Number(button.dataset.packet) || null;
      renderPacketDescription();
    });
    button.addEventListener("pointerleave", () => {
      hoveredPacket = null;
      renderPacketDescription();
    });
    trace.append(button);
    return button;
  });

  function packetLabel(packet) {
    const status = { "in-flight": "In flight", delivered: "Delivered", dropped: "Dropped" }[packet.state];
    return "Packet " + packet.id + " · " + status + " · " + routeText(packet.path) + " · " + packet.detail;
  }

  function renderPacketDescription() {
    const packet = simulation.history.find(entry => entry.id === (hoveredPacket ?? selectedPacket));
    let message = "Start traffic to see individual packet outcomes.";
    if (simulation.history.length) {
      message = packet ? packetLabel(packet) : "Select a packet to see its path and delivery status.";
    }
    write("packet-description", message);
  }

  function renderTrace() {
    const { history, stats } = simulation;
    if (selectedPacket !== null && !history.some(packet => packet.id === selectedPacket)) selectedPacket = null;
    if (hoveredPacket !== null && !history.some(packet => packet.id === hoveredPacket)) hoveredPacket = null;
    for (const [index, button] of traceButtons.entries()) {
      const packet = history[index];
      button.disabled = !packet;
      button.dataset.packet = packet?.id ?? "";
      button.dataset.state = packet?.state ?? "empty";
      const label = packet ? packetLabel(packet) : "";
      button.title = label;
      button.setAttribute("aria-label", label || "Unused packet slot");
      button.setAttribute("aria-pressed", String(!!packet && packet.id === selectedPacket));
    }
    write("packet-total", stats.sent + " sent · " + stats.dropped + " dropped");
    renderPacketDescription();
  }

  let oldPathKey = "";
  function renderRoute() {
    const { path, cost } = simulation.sourceRoute;
    const key = routeText(path) + (simulation.isOnline("B") ? "" : "-offline");
    if (oldPathKey !== key) {
      oldPathKey = key;
      const pieces = [];
      if (path) {
        for (const [index, id] of path.entries()) {
          if (index > 0) pieces.push(attributes(html("span", "route-arrow", "→"), { "aria-hidden": "true" }));
          const emphasis = index === 0 || index === path.length - 1 ? " endpoint" : "";
          const offline = simulation.isOnline(id) ? "" : " offline";
          pieces.push(html("span", "route-hop" + emphasis + offline, id));
        }
      } else {
        pieces.push(html("span", "route-empty", "No route"));
      }
      const route = element("route-path");
      route.replaceChildren(...pieces);
      route.setAttribute("aria-label", routeText(path));
    }

    if (path) {
      const hops = path.length - 1;
      const routeCost = simulation.metric === "etx" ? " · ETX " + cost.toFixed(2) : "";
      write("route-meta", hops + (hops === 1 ? " hop" : " hops") + routeCost);
    } else {
      write("route-meta", "S cannot reach T");
    }
    element("status").dataset.tone = simulation.state;
    write("status-label", stateLabels[simulation.state]);
  }

  function renderMetrics() {
    const { delivered, dropped, sent } = simulation.stats;
    const completed = delivered + dropped;
    write("delivery", completed ? Math.round(100 * delivered / completed) + "%" : "—");
    write("delivery-detail", completed ? delivered + " of " + completed + " completed" : sent ? "Packets in flight" : "No packets yet");
    const ticks = simulation.change ? simulation.tick - simulation.change.tick : simulation.lastConvergence;
    write("convergence", ticks === null ? "—" : timeText(ticks));
    const caption = simulation.change ? "Finding new paths" : ticks === null ? "Time to settle" : "Simulated time";
    write("convergence-detail", caption);
  }

  function renderInspector() {
    const node = NODES.find(entry => entry.id === selectedNode);
    const { online, neighbors, route } = simulation.inspect(selectedNode);
    write("node-id", selectedNode);
    write("node-name", node.role + " node");
    write("node-caption", online ? "Select any node on the map" : "This relay is offline");
    const next = selectedNode === "T" ? "Local delivery" : route.path?.[1] ?? "—";
    write("node-next", online ? next : "—");
    write("node-peers", online ? neighbors.join(", ") || "None" : "—");
  }

  function renderEvents() {
    if (previousEvent === simulation.events[0]) return;
    previousEvent = simulation.events[0];
    const events = simulation.events.map(entry => {
      const time = html("time", "", timeText(entry.tick));
      time.dateTime = "PT" + (entry.tick / 10).toFixed(1) + "S";
      const message = html("span", "event-message", entry.message);
      message.dataset.tone = entry.tone;
      const row = html("li", "");
      row.title = entry.category;
      row.append(time, message);
      return row;
    });
    element("events").replaceChildren(...events);
  }

  function renderScenarioNote() {
    const { scenario, state, metric } = simulation;
    const settling = state === "converging";
    const details = {
      healthy: settling
        ? "The restored links are being advertised to the rest of the mesh."
        : "Traffic starts on the upper path. The lower path stays available as a backup.",
      relay: settling
        ? "B is offline. Its neighbors remove it from their routing tables after missing HELLOs."
        : "The mesh can reach T again. The source has switched to a route that avoids B.",
      weak: settling
        ? "B–T stays connected, but only 38% of its data attempts succeed."
        : metric === "hops"
          ? "Hop count still chooses B–T because the upper path takes fewer hops."
          : "ETX takes an extra hop to avoid B–T. Compare routes to see the effect on delivery.",
      partition: settling
        ? "Both links out of S are down. The routers are still learning about the split."
        : "The rest of the mesh is connected, but S has no link into it.",
    };
    const copy = details[scenario] + (settling && !running ? " Start traffic or step to continue." : "");
    write("scenario-copy", copy);
    element("scenario-note").dataset.tone = settling || scenario === "weak" ? "warning" : state;
  }

  function renderControls() {
    for (const button of scenarioButtons) {
      button.setAttribute("aria-pressed", String(button.dataset.scenario === simulation.scenario));
    }
    element("compare").hidden = simulation.scenario !== "weak";
    element("metric").value = simulation.metric;
    element("step").disabled = running;
    element("run").dataset.running = String(running);
    write("run-label", running ? "Pause" : simulation.tick ? "Resume" : "Start traffic");
    element("run-icon").setAttribute("href", running ? "#i-pause" : "#i-play");
    element("control-traffic").setAttribute("aria-pressed", String(showControl));
    element("control-key").hidden = !showControl;
    write("clock", timeText(simulation.tick));
  }

  function render() {
    renderControls();
    renderMap();
    renderRoute();
    renderMetrics();
    renderInspector();
    renderTrace();
    renderEvents();
    renderScenarioNote();
    drawMotion();
  }

  function step() {
    simulation.step();
    lastTickAt = performance.now();
    render();
  }

  function animate(now) {
    drawMotion(now);
    if (running) animation = requestAnimationFrame(animate);
  }

  function run({ advance = true } = {}) {
    if (running) return;
    running = true;
    if (advance) step();
    else {
      lastTickAt = performance.now();
      render();
    }
    timer = setInterval(step, STEP_DURATION);
    animation = requestAnimationFrame(animate);
  }

  function stop() {
    if (!running) return;
    running = false;
    clearInterval(timer);
    cancelAnimationFrame(animation);
    render();
  }

  function toggleRun() {
    if (running) stop();
    else run();
  }

  function reset() {
    stop();
    simulation.reset();
    selectedNode = "S";
    selectedPacket = hoveredPacket = null;
    element("events").scrollTop = 0;
    render();
  }

  function applyScenario(scenario) {
    if (simulation.setScenario(scenario)) render();
  }

  function setPresenting(active) {
    presenting = active;
    document.body.classList.toggle("is-presenting", active);
    element("present").setAttribute("aria-pressed", String(active));
    element("present-icon").setAttribute("href", active ? "#i-shrink" : "#i-enlarge");
    write("present-label", active ? "Exit presentation" : "Present");
  }

  async function togglePresentation() {
    if (presenting) {
      setPresenting(false);
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => {});
      return;
    }
    setPresenting(true);
    window.scrollTo(0, 0);
    try {
      await document.documentElement.requestFullscreen?.();
    } catch {
      // The enlarged layout is usable even if fullscreen is blocked by an embed.
    }
  }

  function showDialog(id) {
    resumeAfterDialog = running;
    stop();
    element(id).showModal();
  }

  function renderComparison() {
    const results = compareMetrics();
    const rows = results.map(result => {
      const share = result.delivered / result.sent * 100;
      const percentage = share.toFixed(1) + "%";
      const row = html("div", "result-row");
      row.dataset.metric = result.metric;

      const heading = html("div", "result-title");
      heading.append(html("h3", "", METRICS[result.metric]), html("strong", "", percentage));
      const path = html("p", "result-path", routeText(result.route));
      const meter = attributes(html("div", "result-meter"), {
        role: "meter", "aria-label": METRICS[result.metric] + " delivery rate",
        "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": share.toFixed(1),
      });
      const fill = html("div", "result-fill");
      fill.style.width = percentage;
      meter.append(fill);
      const stats = result.route.length - 1 + " hops · " + result.delivered + " delivered · " + result.dropped + " dropped";
      row.append(heading, path, meter, html("p", "result-packets", stats));
      return row;
    });
    element("comparison-results").replaceChildren(...rows);
    const [byHops, byEtx] = results;
    const extra = byEtx.delivered - byHops.delivered;
    write("comparison-takeaway", "The longer ETX route delivered " + extra + " more packets by avoiding the weak link.");
  }

  element("run").addEventListener("click", toggleRun);
  element("step").addEventListener("click", step);
  element("reset").addEventListener("click", reset);
  element("present").addEventListener("click", togglePresentation);
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement) setPresenting(false);
  });

  for (const button of scenarioButtons) {
    button.addEventListener("click", () => applyScenario(button.dataset.scenario));
  }
  element("metric").addEventListener("change", event => {
    simulation.setMetric(event.target.value);
    render();
  });
  element("control-traffic").addEventListener("click", () => {
    showControl = !showControl;
    renderControls();
    drawMotion();
  });
  element("guide").addEventListener("click", () => showDialog("guide-dialog"));
  element("compare").addEventListener("click", () => {
    renderComparison();
    showDialog("compare-dialog");
  });

  for (const close of document.querySelectorAll("[data-close]")) {
    const dialog = element(close.dataset.close);
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => {
      if (resumeAfterDialog) run({ advance: false });
      resumeAfterDialog = false;
    });
  }
  narrowMap.addEventListener("change", layoutMap);
  reducedMotion.addEventListener("change", () => drawMotion());

  document.addEventListener("keydown", event => {
    if (event.repeat || event.metaKey || event.ctrlKey || event.altKey) return;
    if (document.querySelector("dialog[open]") || event.target.closest("input, select, textarea, [contenteditable]")) return;
    if (event.key === " " && !event.target.closest("a, button, summary, [role='button']")) {
      event.preventDefault();
      toggleRun();
    } else if (event.key === "." && !running) {
      step();
    } else if (event.key.toLowerCase() === "r") {
      reset();
    } else if (event.key.toLowerCase() === "f") {
      togglePresentation();
    } else if (/^[1-4]$/.test(event.key)) {
      applyScenario(Object.keys(SCENARIOS)[Number(event.key) - 1]);
    } else if (event.key === "Escape" && presenting && !document.fullscreenElement) {
      setPresenting(false);
    }
  });

  layoutMap();
  render();
})();
