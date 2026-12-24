// Front page. ARGUS numbers are read from the saved results, never typed here.

const strategy = (name) => scans.table.find((entry) => entry.name === name);
const edgeSearch = strategy("Edge search");
const regularGrid = strategy("Regular grid");

let homeCount = 24;
let homeTimer = null;

function drawHome() {
  const demo = scans.demos[typicalCoupon];
  for (const [id, kind] of [
    ["homeGrid", "Grid"],
    ["homeEdge", "Boundary"],
  ]) {
    const path = probePath(kind, typicalCoupon, 24).slice(0, homeCount);
    const mean = predictMap(demo.e, path);
    const mask = mean.map((value) => homeCount > 0 && value >= scans.mapper.cut);
    drawDuel(id, mask, demo.y, path, demo.e);
    $(id + "Iou").textContent = homeCount ? scanOverlap(mask, demo.y).toFixed(2) : "—";
  }
  $("homeCount").textContent = `${homeCount} of 256 positions read`;
}

function stopHome() {
  clearInterval(homeTimer);
  homeTimer = null;
  $("homePlay").textContent = "Play";
}
leaving.push(stopHome);

/** Add one reading at a time, hold the finished map for a moment, then start again. */
function playHome() {
  stopHome();
  $("homePlay").textContent = "Pause";
  let held = 0;
  homeTimer = setInterval(() => {
    if (homeCount < 24) homeCount++;
    else if (++held > 14) held = homeCount = 0;
    drawHome();
  }, 260);
}

$("homePlay").onclick = () => (homeTimer ? stopHome() : playHome());
$("homeScan").onclick = () => show("scanTab");
{
  const [plate, impact] = scans.demos[typicalCoupon].coupon.split(" ");
  $("homeWhich").textContent =
    `Measured coupon, ${plate.replace("mm", " mm plate")}, ${parseFloat(impact)} J impact, ` +
    "chosen because its scores sit closest to the averages. The map wraps from top to bottom.";
}
opened.homeTab = () => {
  drawHome();
  if (!matchMedia("(prefers-reduced-motion:reduce)").matches) playHome();
};

const HELD = ["✓", "Held up", "#45dcbc"];
const PARTLY = ["◐", "Unsettled", "#ffb454"];
const FAILED = ["✕", "Did not hold up", "#ff7aa2"];
const firstPanel = panelTest.edge_minus.Grid;
const fixedPanel = structTest.strategies.edge_minus_grid;
const glassEdge = glassTest.strategies.simulated.Boundary["24"].iou;
const glassGrid = glassTest.strategies.simulated.Grid["24"].iou;
const glassGain = glassTest.compare.simulated["24"];
const mean3 = (values) => average(values).toFixed(3);

function findings() {
  const dentError = (test, model) => dents[test].models[model].mae.toFixed(2);
  const dimOverlap = (recipe) => {
    const runs = bench.seeds.rows.filter((run) => run.kind === recipe);
    return percent(average(runs.map((run) => run.test.Dim[IOU])));
  };
  return [
    {
      verdict: HELD,
      title: "Follow the damage edge",
      text:
        `Six coupons, 24 of 256 calibrated map cells. Overlap ${edgeSearch.mean.toFixed(3)} against ` +
        `${regularGrid.mean.toFixed(3)} for a regular grid.`,
      tab: "scanTab",
    },
    {
      verdict: HELD,
      title: "Edge search on another lab's glass-fiber panels",
      text:
        `Nine panels, nine traced damage outlines. Overlap ${mean3(glassEdge)} against ` +
        `${mean3(glassGrid)}, ahead on ${glassGain.wins} of 9. The probe readings were simulated.`,
      tab: "scanTab",
    },
    {
      verdict: HELD,
      title: "Read the whole dent, not only its depth",
      text:
        `Error in hidden damage radius fell from ${dentError("B", "Depth")} to ` +
        `${dentError("B", "Shape, familiar thickness")} mm on ${dents.test} coupons.`,
      tab: "dentTab",
    },
    {
      verdict: HELD,
      title: "Train on varied lighting",
      text:
        `Overlap in dim light rose from ${dimOverlap("plain")} to ${dimOverlap("robust")}, ` +
        "averaged over three training runs. The ten test parts had been used in earlier versions.",
      tab: "visionTab",
    },
    {
      verdict: HELD,
      title: "Train a stronger network on a public benchmark",
      text:
        `Image average precision ${percent(average(pretrained.map((run) => run.ap)))} over ` +
        "three runs, against 95.4% published for KolektorSDD2. I had scored other models on " +
        "these test images before.",
      tab: "visionTab",
    },
    {
      verdict: PARTLY,
      title: "Edge search on a stiffened panel",
      text:
        `First test ${signed(firstPanel.mean)}, too uncertain to count. After I fixed the echo ` +
        `reading it was ${signed(fixedPanel.mean)}, but those sites had been scored before.`,
      tab: "scanTab",
    },
    {
      verdict: PARTLY,
      title: "Let the surface network rank weld X-rays",
      text:
        `It passed its preset target of 0.70 with an AUC of ${xrResult.auc.toFixed(3)}. Plain ` +
        `image contrast then scored ${xrBase.contrast.toFixed(3)}, so the network adds nothing here.`,
      tab: "xrayTab",
    },
    {
      verdict: FAILED,
      title: "Shorten the probe's route",
      text:
        `Edge search moves ${average(travel.Boundary).toFixed(0)} mm for 24 readings, a grid ` +
        `${average(travel.Grid).toFixed(0)} mm. A version that counts its own travel gained ` +
        `${signed(lockedTravel.gain.mean)} in the same budget, but on only ${lockedTravel.gain.wins} ` +
        `of ${lockedTravel.gain.panels} coupons. The rule set in advance needed 5.`,
      tab: "scanTab",
    },
    {
      verdict: FAILED,
      title: "Let a camera guide the probe",
      text:
        `The camera-aware strategy scored ${signed(scans.trust.Boundary[0])} against edge ` +
        "search, which ignores the camera.",
      tab: "scanTab",
    },
    {
      verdict: FAILED,
      title: "Use dent shape on a new plate thickness",
      text:
        `Error went from ${dentError("A", "Depth")} to ` +
        `${dentError("A", "Shape, new thickness")} mm, no better than depth alone.`,
      tab: "dentTab",
    },
    {
      verdict: FAILED,
      title: "Move the surface model to a new product",
      text:
        `Overlap fell from ${percent(bench.net.Original[IOU])} to ` +
        `${percent(bench.blind.unet.iou)} in a blind test on 1,004 images.`,
      tab: "visionTab",
    },
  ];
}

{
  const count = (kind) => findings().filter(({ verdict }) => verdict === kind).length;
  $("tally").textContent =
    `${count(HELD)} ideas held up, ${count(PARTLY)} are unsettled and ${count(FAILED)} failed.`;
}
for (const { verdict, title, text, tab } of findings()) {
  const [icon, word, color] = verdict;
  const item = document.createElement("li");
  item.innerHTML =
    `<div class="verdict"><span style="color:${color}">${icon}</span>${word}</div>` +
    `<div><h3>${title}</h3><p>${text}</p></div>` +
    `<button aria-label="See it: ${title}">See it →</button>`;
  item.querySelector("button").onclick = () => {
    show(tab);
  };
  $("findings").append(item);
}

/** Three gains with their 95% intervals. One axis, one unit, one color. */
function drawIntervals() {
  const tests = [
    ["Six flat coupons", "rules locked first", ...scans.edge.Grid],
    ["Nine glass-fiber panels", "rules locked first, simulated readings", glassGain.mean, glassGain.low, glassGain.high],
    ["Stiffened panel", "rules locked first", firstPanel.mean, ...firstPanel.ci],
    ["Same panel, fixed reading", "second look", fixedPanel.mean, ...fixedPanel.ci],
  ];
  const xOf = (gain) => 310 + (gain + 0.05) * 1300;
  const ticks = [-0.05, 0, 0.05, 0.1, 0.15].map(
    (gain) =>
      `<path d="M${xOf(gain)} 12V218" stroke="${gain ? "#1d3a4e" : "#8aa5b8"}"/>` +
      `<text x="${xOf(gain)}" y="240" text-anchor="middle">${gain ? signed(gain, 2) : "0"}</text>`,
  );
  const lines = tests.map(([name, how, mean, low, high], k) => {
    const y = 40 + 50 * k;
    return `<g>
      <title>${name}: ${signed(mean)} (95% interval ${signed(low)} to ${signed(high)})</title>
      <rect x="0" y="${y - 24}" width="640" height="48" fill="transparent"/>
      <text class="name" x="0" y="${y - 2}">${name}</text>
      <text x="0" y="${y + 16}">${how}</text>
      <text class="name" x="284" y="${y + 5}" text-anchor="end">${signed(mean)}</text>
      <line x1="${xOf(low)}" x2="${xOf(high)}" y1="${y}" y2="${y}" stroke="var(--edge)" stroke-width="2"/>
      <circle cx="${xOf(mean)}" cy="${y}" r="6" fill="var(--edge)" stroke="#0a1522" stroke-width="2"/>
    </g>`;
  });
  $("forest").innerHTML = [...ticks, ...lines].join("");
}
drawIntervals();
