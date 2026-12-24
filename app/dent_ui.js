// Dent check: the measured dent, the estimated damage size and the measured one.

const MM_PER_PIXEL = 39.95 / 425; // the 85 x 85 dent map, drawn at 5 pixels per point
const millimeters = (value, digits = 1) => value.toFixed(digits) + " mm";

function drawDent() {
  const coupon = dents.demo.find((dent) => dent.name === $("dnCoupon").value);
  const [estimate, limit] = coupon[$("dnModel").value];
  const depths = atob(coupon.map); // one byte per point
  const g = ctx("dnMap");
  for (let i = 0; i < 85 * 85; i++) {
    const v = Math.sqrt(depths.charCodeAt(i) / 255);
    g.fillStyle = `rgb(${20 + 235 * v},${46 + 150 * v},${67 + 20 * v})`;
    g.fillRect((i % 85) * 5, Math.floor(i / 85) * 5, 5, 5);
  }
  const circles = [
    [coupon.true, "#ff6192", []],
    [estimate, "#64ead3", []],
    [limit, "#fff", [8, 7]],
  ];
  g.lineWidth = 3;
  for (const [radius, color, dash] of circles) {
    g.beginPath();
    g.setLineDash(dash);
    g.strokeStyle = color;
    g.arc(212.5, 212.5, radius / MM_PER_PIXEL, 0, 7);
    g.stroke();
  }

  $("dnPred").textContent = millimeters(estimate);
  $("dnTrue").textContent = millimeters(coupon.true);
  $("dnUp").textContent = millimeters(limit);
  $("dnNote").textContent =
    `Dent depth about ${millimeters(coupon.depth, 2)}. The suggested limit ` +
    `${limit >= coupon.true ? "covers" : "misses"} the measured damage.`;
}
opened.dentTab = drawDent;

for (const { name } of dents.demo) $("dnCoupon").add(new Option(name, name));
{
  // Open on a typical error, not the best one.
  const error = (dent) => Math.abs(dent.Shape[0] - dent.true);
  const ranked = [...dents.demo].sort((a, b) => error(a) - error(b));
  $("dnCoupon").value = ranked[8].name;
}
$("dnCoupon").onchange = $("dnModel").onchange = drawDent;

const DENT_TESTS = [
  { key: "B", label: "Familiar thickness, new layup", model: "Shape, familiar thickness" },
  { key: "A", label: "New thickness", model: "Shape, new thickness" },
];
for (const { key, label, model } of DENT_TESTS) {
  const { models, shape_minus_depth: change } = dents[key];
  const error = (name) => millimeters(models[name].mae, 2);
  const [mean, low, high] = change.map((value) => signed(value, 2));
  addRow("dnRows", [
    label,
    error("No dent"),
    error("Depth"),
    `<b>${error(model)}</b>`,
    `${mean} (${low} to ${high})`,
  ]);
}
$("dnText").textContent =
  `Models were developed on ${dents.dev} thinner coupons and tested on ${dents.test} coupons ` +
  "with 24 plies. When training included 24-ply plates of the other layup, reading the full " +
  "dent shape beat depth alone. When 24-ply plates were entirely new, it did not. The scan " +
  "limit was designed to cover 90% of coupons and covered " +
  `${percent(dents.B.models["Shape, familiar thickness"].coverage)}, so it is cautious.`;
