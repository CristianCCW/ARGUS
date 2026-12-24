// Trace one pixel through every tree, and credit each feature with the change it caused.

const FEATURES = ["Intensity"];
for (const width of [3, 9, 25]) {
  const kinds = ["Local contrast", "Local variation", "Normalized contrast"];
  kinds.push("Vertical contrast", "Horizontal contrast");
  for (const kind of kinds) FEATURES.push(`${kind} · ${width} px`);
}
for (const width of [5, 17]) {
  for (const kind of ["Patch darkness", "Vertical darkness", "Horizontal darkness"]) {
    FEATURES.push(`${kind} · ${width} px`);
  }
}

/** Explain the Extra Trees score of one pixel. Returns that score, between 0 and 1. */
function explainAt(pixel) {
  if (usesNet() || !gray) return;
  const features = pixelFeatures(gray);
  const credit = Array(FEATURES.length).fill(0);
  let start = 0;
  for (const [feature, threshold, left, right, value] of trees) {
    start += value[0] / trees.length;
    let node = 0;
    while (left[node] >= 0) {
      const k = feature[node];
      const next = features[k][pixel] <= threshold[node] ? left[node] : right[node];
      credit[k] += (value[next] - value[node]) / trees.length;
      node = next;
    }
  }
  const score = credit.reduce((sum, change) => sum + change, start);

  $("whyPixel").textContent =
    `Column ${(pixel % 160) + 1}, row ${Math.floor(pixel / 160) + 1} · root mean ` +
    `${start.toFixed(3)} → leaf mean ${score.toFixed(3)}. Largest changes along the decision ` +
    "paths. Correlated features can share credit.";
  $("bars").replaceChildren();
  const ranked = [...credit.entries()].sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
  for (const [k, change] of ranked.slice(0, 6)) {
    const color = change < 0 ? "#ffac96" : "#64ead3";
    const width = Math.min(100, Math.abs(change) * 200);
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.style.background = `linear-gradient(90deg,${color}33 ${width}%,transparent 0)`;
    bar.textContent = `${FEATURES[k]}   ${change > 0 ? "+" : ""}${change.toFixed(4)}`;
    $("bars").append(bar);
  }
  return score;
}

$("explain").onclick = () => {
  if (!scores) return;
  const peak = scores.reduce((best, score) => Math.max(best, score), 0);
  explainAt(scores.indexOf(peak));
};
for (const id of ["raw", "seg"]) {
  $(id).onclick = (event) => {
    const { width, height } = event.target.getBoundingClientRect();
    const x = Math.floor((event.offsetX * 160) / width);
    const y = Math.floor((event.offsetY * 400) / height);
    explainAt(x + 160 * y);
  };
}
