// Nine glass-fiber panels: replay both routes on a traced outline, and compare the averages.
{
  const saved = glassTest.strategies;
  const score = (kind, budget = "24", readings = "simulated") => average(saved[readings][kind][budget].iou);
  const CELL = 6.25; // millimetres
  /** Travel over a grid when every second row is walked backwards, the shorter way. */
  function gridTravel(budget) {
    const cellsOf = (r) => glassView.grid[budget].filter((cell) => row(cell) === r);
    const rows = [...new Set(glassView.grid[budget].map(row))].map(cellsOf);
    const order = rows.flatMap((line, i) => (i % 2 ? [...line].reverse() : line));
    const steps = order.slice(1).map((cell, i) => Math.sqrt(distance2(cell, order[i])));
    return CELL * steps.reduce((sum, step) => sum + step, 0);
  }
  let panel = 0;
  let count = 24;
  let timer = null;

  function drawGlass() {
    const demo = glassView.demos[panel];
    const layout = count <= 12 ? 12 : count <= 24 ? 24 : 48;
    const routes = [
      ["glassGrid", glassView.grid[layout].slice(0, count)],
      ["glassEdge", demo.path.slice(0, count)],
    ];
    for (const [id, path] of routes) {
      const mask = predictMap(demo.e, path).map((v) => count > 0 && v >= scans.mapper.cut);
      drawDuel(id, mask, demo.y, path, demo.e, demo.outline);
      $(id + "Iou").textContent = count ? scanOverlap(mask, demo.y).toFixed(2) : "–";
    }
    $("glassBudget").value = count;
    $("glassCount").textContent = `${count} of 256 readings`;
    [...$("laminates").children].forEach((button, i) =>
      button.setAttribute("aria-pressed", String(i === panel)),
    );
    [...$("glassPlot").querySelectorAll("g[role]")].forEach((g, i) => g.classList.toggle("on", i === panel));
  }

  function stopGlass() {
    clearInterval(timer);
    timer = null;
    $("glassPlay").textContent = "Play";
  }
  leaving.push(stopGlass);

  function choosePanel(index) {
    panel = index;
    drawGlass();
  }

  $("glassPlay").onclick = () => {
    if (timer) return stopGlass();
    if (count >= 24) count = 0;
    $("glassPlay").textContent = "Pause";
    timer = setInterval(() => {
      count++;
      drawGlass();
      if (count === 24 || count === 48) stopGlass();
    }, 280);
  };
  $("glassBudget").oninput = () => {
    stopGlass();
    count = +$("glassBudget").value;
    drawGlass();
  };

  // One row per panel: a dot for each route, joined by a line.
  const xOf = (iou) => 56 + (iou - 0.6) * 1240;
  const parts = [
    `<circle cx="62" cy="10" r="6" fill="var(--grid)"/><text x="74" y="15">Regular grid</text>`,
    `<circle cx="178" cy="10" r="6" fill="var(--edge)"/><text x="190" y="15">Edge search</text>`,
  ];
  for (const tick of [0.6, 0.7, 0.8, 0.9]) {
    parts.push(
      `<path d="M${xOf(tick)} 28V346" stroke="#1d3a4e"/>` +
        `<text x="${xOf(tick)}" y="365" text-anchor="middle">${tick.toFixed(1)}</text>`,
    );
  }
  glassTest.specimens.forEach((name, i) => {
    const y = 46 + 36 * i;
    const [grid, edge] = ["Grid", "Boundary"].map((kind) => saved.simulated[kind]["24"].iou[i]);
    const words = `${name}: grid ${grid.toFixed(3)}, edge search ${edge.toFixed(3)}`;
    parts.push(
      `<g role="button" tabindex="0" aria-label="${words}. Show this panel"><title>${words}</title>` +
        `<rect class="back" x="0" y="${y - 17}" width="440" height="34" rx="6" fill="transparent"/>` +
        `<text class="name" x="6" y="${y + 5}">${name}</text>` +
        `<path d="M${xOf(grid)} ${y}H${xOf(edge)}" stroke="#6f8798" stroke-width="2"/>` +
        `<circle cx="${xOf(grid)}" cy="${y}" r="6" fill="var(--grid)" stroke="#0a1522" stroke-width="2"/>` +
        `<circle cx="${xOf(edge)}" cy="${y}" r="6" fill="var(--edge)" stroke="#0a1522" stroke-width="2"/></g>`,
    );
    const button = document.createElement("button");
    button.textContent = name;
    button.onclick = () => choosePanel(i);
    $("laminates").append(button);
  });
  $("glassPlot").innerHTML = parts.join("");
  $("glassPlot")
    .querySelectorAll("g[role]")
    .forEach((g, i) => {
      g.onclick = () => choosePanel(i);
      g.onkeydown = (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault(); // the space bar would scroll the page
        choosePanel(i);
      };
    });

  const gain = glassTest.compare.simulated["24"];
  const early = glassTest.compare.simulated["12"];
  const rough = glassTest.compare["one in ten bad"]["24"];
  $("glassText").textContent =
    `With 24 readings edge search averaged ${score("Boundary").toFixed(3)} and the grid ` +
    `${score("Grid").toFixed(3)}, a gain of ${signed(gain.mean)} (95% interval ${signed(gain.low)} to ` +
    `${signed(gain.high)}). It led on ${gain.wins} of 9 panels. The locked rule asked for an interval ` +
    `above zero and at least 8 wins, so this counts as confirmed. With one reading in ten replaced ` +
    `by a random value the gain was ${signed(rough.mean)}, on ${rough.wins} of 9.`;
  $("glassLimits").textContent =
    `Two limits. With 12 readings there was no gain (${signed(early.mean)}). And the probe moved ` +
    `${average(saved.simulated.Boundary["24"].travel).toFixed(0)} mm against ` +
    `${gridTravel(24).toFixed(0)} mm for a grid walked back and forth. A grid with 48 readings moves ` +
    `${gridTravel(48).toFixed(0)} mm and scores ${score("Grid", "48").toFixed(3)}, better than edge search ` +
    "with 24. So edge search pays off when each reading is expensive, not when moving is.";
  opened.scanTab = ((drawScanTab) => () => {
    drawScanTab();
    drawGlass();
  })(opened.scanTab);
}
