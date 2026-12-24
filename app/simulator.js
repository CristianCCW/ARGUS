// Scan challenge: simulated panels and three simple strategies. Same equations as src/build.py.

const MAX_PROBES = 48;
const MANUAL = 3; // position of "Manual" in the strategy menu
const STRATEGY_NOTES = [
  "Every third probe prioritizes coverage. Others follow surface cues and strong echoes.",
  "Probe the most distant unvisited cell. Ties follow row order.",
  "Prioritize bright areas with a spacing bonus.",
  "Click unvisited cells on the left. Reset clears your route.",
];

let demo; // the panel on screen: o is the surface cue, e the echoes, y the true damage
let probes = []; // cells read so far, in order
let probeCount = 0;
let manualRoute = [];
let simTimer = null;

/** Damage score of one cell, from the surface cue and the echoes read so far. */
function simScore(cell) {
  if (!probes.length) return 0;
  let nearest = Infinity;
  let nearestEcho = 0;
  let evidence = 0;
  for (const probe of probes) {
    const d = distance2(cell, probe);
    if (d < nearest) {
      nearest = d;
      nearestEcho = demo.e[probe];
    }
    evidence += Math.exp(-d / 4) * (demo.e[probe] - 0.32);
  }
  const features = [
    demo.o[cell],
    nearestEcho,
    Math.sqrt(nearest),
    nearestEcho * Math.exp(-nearest / 5),
    evidence,
    1,
  ];
  return logistic(features.reduce((sum, value, k) => sum + value * data.weights[k], 0));
}

function drawCueAndRoute() {
  const g = ctx("map");
  for (const cell of cells) {
    const cue = demo.o[cell];
    g.fillStyle = `rgb(${24 + 225 * cue},${49 + 128 * cue},65)`;
    g.fillRect(column(cell) * 32, row(cell) * 32, 31, 31);
  }
  const center = (cell) => [column(cell) * 32 + 16, row(cell) * 32 + 16];
  g.strokeStyle = "#ffffff80";
  g.lineWidth = 2;
  g.beginPath();
  for (const probe of probes) g.lineTo(...center(probe));
  g.stroke();
  for (const probe of probes) {
    g.fillStyle = probe === probes.at(-1) ? "#5effdb" : "white";
    g.beginPath();
    g.arc(...center(probe), 7, 0, 7);
    g.fill();
  }
}

function drawScoreMap(scores, showTruth) {
  const g = ctx("heat");
  for (const cell of cells) {
    const left = column(cell) * 32;
    const top = row(cell) * 32;
    g.fillStyle = scoreColor(scores[cell]);
    g.fillRect(left, top, 31, 31);
    if (showTruth && demo.y[cell]) {
      g.strokeStyle = "#ff87aa";
      g.lineWidth = 2;
      g.strokeRect(left + 2, top + 2, 27, 27);
    }
  }
}

/** The same scores as bars on a turning floor, drawn from back to front. */
function drawScoreBars(scores, showTruth) {
  const g = ctx("heat");
  const angle = ($("angle").value * Math.PI) / 180;
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  const floor = cells.map((cell) => {
    const x = column(cell) - 7.5;
    const y = row(cell) - 7.5;
    return [cell, x * cos - y * sin, x * sin + y * cos];
  });
  floor.sort((a, b) => a[2] - b[2]);
  for (const [cell, x, depth] of floor) {
    const left = 256 + x * 21 - 8;
    const height = 155 * scores[cell];
    const top = 330 + depth * 11 - height;
    g.fillStyle = scoreColor(scores[cell]);
    g.fillRect(left, top, 16, height + 6);
    g.fillStyle = showTruth && demo.y[cell] ? "#ff87aa" : "#a0c7d4";
    g.fillRect(left, top, 16, 3);
  }
}

function overlapText(scores, showTruth) {
  if (!showTruth) return "Hidden";
  if (!probeCount) return "—";
  const both = cells.filter((cell) => scores[cell] >= 0.5 && demo.y[cell]).length;
  const either = cells.filter((cell) => scores[cell] >= 0.5 || demo.y[cell]).length;
  return either ? (both / either).toFixed(3) : "Both empty";
}

function drawSimulator() {
  const strategy = $("policy").selectedIndex;
  const manual = strategy === MANUAL;
  probes = (manual ? manualRoute : demo.paths[strategy]).slice(0, probeCount);

  $("budget").value = probeCount;
  $("count").textContent = `${probeCount} / ${MAX_PROBES}`;
  $("why").textContent = STRATEGY_NOTES[strategy];
  for (const id of ["budget", "play", "step", "target"]) $(id).disabled = manual;

  const scores = cells.map(simScore);
  const showTruth = $("reveal").checked;
  const bars = $("relief").checked;
  $("angle").hidden = !bars;
  ctx("heat").clearRect(0, 0, 512, 512);
  drawCueAndRoute();
  (bars ? drawScoreBars : drawScoreMap)(scores, showTruth);

  $("flags").textContent = probeCount ? scores.filter((score) => score >= 0.5).length : "—";
  $("iou").textContent = overlapText(scores, showTruth);
  const last = probes.at(-1);
  $("detail").textContent = probeCount
    ? `Last probe · row ${1 + row(last)} / col ${1 + column(last)} · echo ${demo.e[last].toFixed(3)}`
    : "Click any cell to take over the scan.";
}

function stopSimulator() {
  clearInterval(simTimer);
  simTimer = null;
  $("play").textContent = "Play";
}
leaving.push(stopSimulator);

function setProbes(count) {
  probeCount = Math.min(MAX_PROBES, count);
  drawSimulator();
  if (probeCount === MAX_PROBES) stopSimulator();
}

function selectPanel() {
  stopSimulator();
  manualRoute = [];
  const panels = data.demos.filter((panel) => panel.mode === $("mode").value);
  demo = panels[$("sample").selectedIndex];
  $("reveal").checked = false;
  setProbes($("policy").selectedIndex === MANUAL ? 0 : 12);
}

/** Clicking the left map takes over the route from any strategy. */
function probeByHand(event) {
  stopSimulator();
  const { width, height } = event.target.getBoundingClientRect();
  const x = Math.floor((event.offsetX * 16) / width);
  const y = Math.floor((event.offsetY * 16) / height);
  const cell = x + 16 * y;
  if (probes.includes(cell) || probeCount >= MAX_PROBES || cell >= 256) return;
  manualRoute = [...probes, cell];
  $("policy").selectedIndex = MANUAL;
  setProbes(manualRoute.length);
}

function playSimulator() {
  if (simTimer) return stopSimulator();
  if (probeCount === MAX_PROBES) setProbes(0);
  $("play").textContent = "Pause";
  simTimer = setInterval(() => setProbes(probeCount + 1), 270);
}

function exportReadings() {
  const lines = probes.map((probe, k) =>
    [k + 1, row(probe) + 1, column(probe) + 1, demo.o[probe], demo.e[probe]].join(","),
  );
  const url = URL.createObjectURL(new Blob([["step,row,col,cue,echo", ...lines].join("\n")]));
  download(`ARGUS-${demo.mode}-${demo.seed}-${$("policy").value}.csv`, url);
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

for (let i = 1; i <= 6; i++) $("sample").add(new Option("Panel 0" + i));
$("sample").onchange = $("mode").onchange = selectPanel;
$("policy").onchange = () => {
  stopSimulator();
  setProbes($("policy").selectedIndex === MANUAL ? manualRoute.length : probeCount);
};
$("reset").onclick = () => {
  stopSimulator();
  manualRoute = [];
  setProbes(0);
};
$("budget").oninput = () => {
  stopSimulator();
  setProbes(+$("budget").value);
};
$("step").onclick = () => {
  stopSimulator();
  setProbes(probeCount + 1);
};
$("target").onclick = () => {
  stopSimulator();
  setProbes(24);
};
$("map").onclick = probeByHand;
$("play").onclick = playSimulator;
$("save").onclick = exportReadings;
$("reveal").onchange = $("relief").onchange = $("angle").oninput = drawSimulator;

for (const [cue, adaptive, coverage, camera, low, high] of data.stats) {
  const means = [adaptive, coverage, camera].map((mean) => mean.toFixed(3));
  addRow("metrics", [cue, ...means, `${low.toFixed(3)} to ${high.toFixed(3)}`]);
}
selectPanel();
