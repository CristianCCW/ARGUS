// Result tables under Surface AI. Every number comes from the saved results.

// Scores saved as [true positives, false positives, false negatives, IoU, precision, recall].
const IOU = 3;

// Four models on the original product.
vision.report.forEach((model, i) => {
  const [name, , ...values] = model;
  addRow("models", [
    i === vision.winner ? `<b>${name}</b>` : name,
    ...values.slice(0, 5).map(percent),
  ]);
});
{
  const [tp, fp, fn, iou, precision, recall] = bench.net.Original;
  const dice = (2 * tp) / (2 * tp + fp + fn);
  addRow("models", ["<b>U-Net</b>", ...[bench.val, iou, precision, recall, dice].map(percent)]);
}
$("interpret").textContent =
  "Extra Trees was the best classical model by validation IoU. Pixel scores are pooled across " +
  `images. The 95% part-bootstrap interval for ${treeModel[0]} IoU is ` +
  `${vision.ci.map(percent).join(" to ")}.`;
{
  const clean = triage.total - triage.positive;
  $("triageText").textContent =
    `At the default threshold, the ${triage.cutoff}-pixel rule flagged ${triage.hits} of ` +
    `${triage.positive} defective views and ${triage.false} of ${clean} clean views. This ` +
    "exploratory rule was added after inspecting initial test results. It does not change the " +
    `masks. Without a rule, Extra Trees marks at least one false pixel on ` +
    `${bench.falseViews.forest} of the ${clean} clean views, and the U-Net on ` +
    `${bench.falseViews.unet}.`;
}

// The same models when the image changes.
function seedCell(recipe, condition) {
  const runs = bench.seeds.rows.filter((run) => run.kind === recipe);
  const values = runs.map((run) => run.test[condition][IOU]);
  const range = `${percent(Math.min(...values))} – ${percent(Math.max(...values))}`;
  return `${percent(average(values))} <small>[${range}]</small>`;
}
for (const condition in bench.net) {
  addRow("stressRows", [
    condition,
    percent(bench.forest[condition][IOU]),
    `<b>${percent(bench.net[condition][IOU])}</b>`,
    seedCell("plain", condition),
    seedCell("robust", condition),
  ]);
}
{
  const [recipe, seed] = bench.seeds.pick;
  $("netInfo").textContent =
    `The app runs the ${recipe === "robust" ? "lighting" : recipe} training, seed ${seed} ` +
    `checkpoint: epoch ${bench.epoch} of 16, threshold ${bench.cut}/255, chosen on validation ` +
    "parts. First six rows use the same 80 industrial views. CrackForest uses 118 road images " +
    "with no tuning. Gallery predictions are saved from Python. Run either model locally to " +
    "recompute them.";
}

// The blind test on a second product.
{
  const both = (product) => average(bench.both.map((run) => run[product].iou));
  const addModel = (name, original, fresh) =>
    addRow("blindRows", [name, percent(original), `<b>${percent(fresh)}</b>`]);
  addModel("Extra Trees, frozen", bench.forest.Original[IOU], bench.blind.trees.iou);
  addModel("U-Net in this app, frozen", bench.net.Original[IOU], bench.blind.unet.iou);
  addModel("U-Net trained on both products · 3-seed mean", both("ksdd"), both("ksdd2"));
}

// Larger networks trained on the official split of the second product.
const pretrained = published.filter((run) => run.name.startsWith("pretrained"));
{
  const scratch = published.filter((run) => run.name.startsWith("scratch"));
  const small = bench.both.map((run) => run.ksdd2);
  const mean = (runs, key) => average(runs.map((run) => run[key]));
  const count = (runs, key, total) => `${Math.round(mean(runs, key))} of ${total}`;
  const addSmall = (name, runs) =>
    addRow("publishedRows", [name, percent(mean(runs, "ap")), percent(mean(runs, "iou")), "—", "—"]);
  const addLarge = (name, ap, runs) =>
    addRow("publishedRows", [
      name,
      ap,
      percent(mean(runs, "iou")),
      count(runs, "missed", 110),
      count(runs, "false_alarms", 894),
    ]);
  addSmall("Small U-Net, frozen, never saw this product", [bench.blind.unet]);
  addSmall("Small U-Net, both products · 3-seed mean", small);
  addLarge("ResNet-18, random start · 1 seed", percent(mean(scratch, "ap")), scratch);
  addLarge(
    "<b>ResNet-18, pretrained · 3-seed mean</b>",
    `<b>${percent(mean(pretrained, "ap"))}</b>`,
    pretrained,
  );
  addRow("publishedRows", ["Published, Božič et al. 2021", "95.4%", "—", "—", "—"]);
}
