// Real ultrasound: replay each strategy's readings and map the damage they reveal.

/** How strongly the readings at two cells are expected to agree. */
const covariance = (a, b) => 0.1225 * Math.exp(-distance2(a, b) / (2 * scans.mapper.ell ** 2));

/** Gaussian-process map from the readings so far, one at a time. Same as src/ultrasound.py. */
function predictMap(echoes, path) {
  const mean = Array(256).fill(0);
  const factors = [];
  for (const probe of path) {
    // Covariance with this probe, after what earlier readings already explain.
    const left = cells.map(
      (cell) =>
        covariance(probe, cell) - factors.reduce((sum, f) => sum + f[probe] * f[cell], 0),
    );
    const variance = left[probe] + 0.0025;
    const surprise = echoes[probe] - mean[probe];
    left.forEach((value, cell) => {
      mean[cell] += (value * surprise) / variance;
    });
    const scale = Math.sqrt(variance);
    factors.push(left.map((value) => value / scale));
  }
  return mean;
}

/** Overlap (IoU) of a damage map with the reference, a string of 0s and 1s. */
function scanOverlap(mask, reference) {
  const damaged = (cell) => reference[cell] === "1";
  const both = cells.filter((cell) => mask[cell] && damaged(cell)).length;
  const either = cells.filter((cell) => mask[cell] || damaged(cell)).length;
  return both / Math.max(1, either);
}

/** The first readings of one strategy. A regular grid needs a layout for each budget. */
function probePath(strategy, demoIndex, count) {
  if (strategy !== "Grid") return scans.paths[strategy][demoIndex].slice(0, count);
  const layout = count <= 12 ? 12 : count <= 24 ? 24 : 48;
  return scans.paths.Grid[layout].slice(0, count);
}

/** The coupon whose two scores sit closest to the averages, not the prettiest one. */
const typicalCoupon = (() => {
  const mean = (name) => scans.table.find((entry) => entry.name === name).mean;
  const distance = (k) =>
    Math.hypot(
      scans.check.Boundary[k] - mean("Edge search"),
      scans.check.Grid[k] - mean("Regular grid"),
    );
  return [...scans.demos.keys()].sort((a, b) => distance(a) - distance(b))[0];
})();

/** Mapped damage, the true border and the probe positions, on a 640 pixel canvas. */
function drawDuel(id, mask, reference, path, echoes, trace) {
  const g = ctx(id);
  g.clearRect(0, 0, 640, 640);
  for (const cell of cells) {
    g.fillStyle = mask[cell] ? "#2fae9b" : "#12293b";
    g.fillRect(column(cell) * 40, row(cell) * 40, 39, 39);
  }
  g.strokeStyle = "#ff7aa2";
  g.lineWidth = 4;
  g.beginPath();
  if (trace) {
    trace.forEach(([x, y]) => g.lineTo(x * 40, y * 40));
    g.closePath();
  } else {
    const damaged = (r, c) => r >= 0 && c >= 0 && r < 16 && c < 16 && reference[16 * r + c] === "1";
    for (let r = 0; r <= 16; r++) {
      for (let c = 0; c <= 16; c++) {
        if (damaged(r, c) !== damaged(r, c - 1)) {
          g.moveTo(c * 40, r * 40);
          g.lineTo(c * 40, r * 40 + 40);
        }
        if (damaged(r, c) !== damaged(r - 1, c)) {
          g.moveTo(c * 40, r * 40);
          g.lineTo(c * 40 + 40, r * 40);
        }
      }
    }
  }
  g.stroke();
  path.forEach((cell, i) => {
    const latest = i === path.length - 1;
    g.beginPath();
    g.arc(column(cell) * 40 + 19.5, row(cell) * 40 + 19.5, latest ? 13 : 8, 0, 7);
    g.fillStyle = echoes[cell] > 0.5 ? "#fff" : "#07121c";
    g.fill();
    g.strokeStyle = latest ? "#ffb454" : "#fff";
    g.lineWidth = latest ? 4 : 2;
    g.stroke();
  });
}

/** Dots at the probe positions: white on damage, larger for the latest one. */
function drawProbes(g, path, echoes) {
  path.forEach((cell, i) => {
    g.beginPath();
    g.arc(column(cell) * 20 + 9.5, row(cell) * 20 + 9.5, i === path.length - 1 ? 6 : 4, 0, 7);
    g.fillStyle = echoes[cell] > 0.5 ? "#fff" : "#0a1a26";
    g.fill();
    g.strokeStyle = "#fff";
    g.lineWidth = 1;
    g.stroke();
  });
}

function paintCells(id, colorOf) {
  const g = ctx(id);
  for (const cell of cells) {
    g.fillStyle = colorOf(cell);
    g.fillRect(column(cell) * 20, row(cell) * 20, 19, 19);
  }
  return g;
}

let scanCount = 24;
let scanTimer = null;

function routeLength(path) {
  let sum = 0;
  for (let j = 1; j < path.length; j++) {
    const a = path[j - 1], b = path[j];
    sum += 2 * Math.hypot(column(a) - column(b), row(a) - row(b));
  }
  return sum;
}

function drawScan() {
  const index = scans.demos.findIndex(
    (demo) => demo.coupon === $("usCoupon").value && demo.cue === $("usCue").value,
  );
  const demo = scans.demos[index];
  const path = probePath($("usKind").value, index, scanCount);
  $("travel").textContent = routeLength(path).toFixed(1) + " mm";
  const layout = scanCount <= 12 ? 12 : scanCount <= 24 ? 24 : 48;
  $("layoutNote").textContent = $("usKind").value === "Grid"
    ? "Row order on the " + layout + "-point grid. A new layout starts at 13 and 25. These are separate plans."
    : "Straight segments on a 2 mm display grid. Excludes positioning, dwell and acceleration.";
  const mean = predictMap(demo.e, path);
  const mask = mean.map((value) => value >= scans.mapper.cut);

  paintCells("usCueMap", (cell) => {
    const cue = demo.o[cell];
    return `rgb(${20 + 225 * cue},${46 + 130 * cue},${67 + 10 * cue})`;
  });
  const faint = (cell) => scoreColor(Math.max(0, Math.min(0.3, mean[cell] * 0.45)));
  const map = paintCells("usMap", (cell) => (mask[cell] ? "#2fae9b" : faint(cell)));
  drawProbes(map, path, demo.e);
  paintCells("usRef", (cell) => (demo.y[cell] === "1" ? "#ff6192" : "#142e43"));

  const hits = path.filter((cell) => demo.e[cell] > 0.5).length;
  $("usBudget").value = scanCount;
  $("usCount").textContent = `${scanCount} / 48`;
  $("usIou").textContent = scanCount ? scanOverlap(mask, demo.y).toFixed(3) : "—";
  $("usNote").textContent = `${hits} of ${scanCount} readings landed on damage.`;
}
opened.scanTab = drawScan;

function stopScan() {
  clearInterval(scanTimer);
  scanTimer = null;
  $("usPlay").textContent = "Play";
}
leaving.push(stopScan);

function setReadings(count) {
  scanCount = Math.min(48, count);
  if (scanCount === 48) stopScan();
  drawScan();
}

for (const coupon of new Set(scans.demos.map((demo) => demo.coupon))) {
  $("usCoupon").add(new Option(coupon.replace("mm", "mm ·").replace("JB", "J"), coupon));
}
for (const kind in scans.names) $("usKind").add(new Option(scans.names[kind], kind));
$("usCoupon").value = "3.2mm 12J";
$("usKind").value = "Boundary";

for (const id of ["usCoupon", "usCue", "usKind"]) {
  $(id).onchange = () => {
    stopScan();
    drawScan();
  };
}
$("usBudget").oninput = () => {
  stopScan();
  setReadings(+$("usBudget").value);
};
$("usStep").onclick = () => {
  stopScan();
  setReadings(scanCount + 1);
};
$("usPlay").onclick = () => {
  if (scanTimer) return stopScan();
  if (scanCount === 48) setReadings(0);
  $("usPlay").textContent = "Pause";
  scanTimer = setInterval(() => setReadings(scanCount + 1), 300);
};

// Results on the six coupons.
for (const result of [...scans.table].sort((a, b) => b.mean - a.mean)) {
  const perCue = result.cue.map((value) => value.toFixed(3));
  addRow("usRows", [
    result.name,
    ...perCue,
    `<b>${result.mean.toFixed(3)}</b>`,
    percent(result.found),
  ]);
}
{
  const { Bayesian, Camera, Boundary } = scans.trust; // Trust minus each, with its interval
  const { Grid } = scans.edge; // edge search minus the grid
  $("usText").textContent =
    `The complete 2020 scan scores ${scans.ceiling.toFixed(3)} against the 2018 reference, ` +
    "because the two scans never match exactly. ARGUS Trust, the planned main strategy, beat " +
    `Bayesian optimization by ${signed(Bayesian[0])} (95% interval ${signed(Bayesian[1])} to ` +
    `${signed(Bayesian[2])}) and camera-led scanning by ${signed(Camera[0])}. It did not beat ` +
    `edge search (${signed(Boundary[0])}), which ignores the camera. Edge search beat the ` +
    `regular grid by ${signed(Grid[0])} (${signed(Grid[1])} to ${signed(Grid[2])}). With only ` +
    "six coupons, these intervals are rough.";
}

// Results on the stiffened panel.
{
  const addSite = (site, area, iou, complete) =>
    addRow("pnRows", [
      site,
      area,
      iou.Grid.toFixed(3),
      `<b>${iou.Boundary.toFixed(3)}</b>`,
      iou.Trust.toFixed(3),
      complete,
    ]);
  for (const [name, site] of Object.entries(panelTest.sites)) {
    if (name === "D6_D7") continue; // used to build the method
    addSite(name, Math.round(site.area) + " mm²", site.iou, site.complete.toFixed(3));
  }
  addSite("Average", "", panelTest.mean, "");
  const gain = panelTest.edge_minus.Grid;
  $("pnText").textContent =
    "On this curved panel with stiffeners, edge search beat the grid on " +
    `${gain.wins} of ${gain.panels} sites, but the average gain of ${signed(gain.mean)} ` +
    `(95% interval ${signed(gain.ci[0])} to ${signed(gain.ci[1])}) is too uncertain to count. ` +
    "Every strategy scored low. The echo reading had a problem beside the stiffeners, " +
    "explained below. Site D1 could not be mapped, and D6/D7 were used to build the method " +
    "and are left out.";
}

// Results after fixing the echo reading beside stiffeners.
{
  const { seeds, agreement, strategies } = structTest;
  const places = {
    edge: "Within 4 mm of a stiffener edge",
    disbond: "Flange peeling off the skin",
    open: "Open skin or flange",
  };
  for (const [key, label] of Object.entries(places)) {
    addRow("fxRows", [
      label,
      seeds[key].old[0].toFixed(3),
      `<b>${seeds[key].new[0].toFixed(3)}</b>`,
    ]);
  }
  const edge = seeds.edge.gain;
  const scan = strategies.edge_minus_grid;
  $("fxText").textContent =
    `At edges the gain is ${signed(edge.mean)} IoU (${signed(edge.ci[0])} to ` +
    `${signed(edge.ci[1])}), on ${edge.wins} of ${edge.panels} sites. Four separate scans of ` +
    `site D4 now agree at ${agreement.new.mean.toFixed(2)} instead of ` +
    `${agreement.old.mean.toFixed(2)}. Rerunning the scan strategies gives edge search ` +
    `${signed(scan.mean)} over the grid (${signed(scan.ci[0])} to ${signed(scan.ci[1])}) on ` +
    `${scan.panels} sites. These sites had been scored before, so this is not a blind ` +
    "confirmation. Damage inside a blue strip stays hidden.";
}
