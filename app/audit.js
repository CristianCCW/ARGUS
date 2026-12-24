// The six coupons one by one, and the price of the better map in travel and time.
{
  /** Edge search against another strategy on each coupon, with the average left when it is removed. */
  function compareCoupons() {
    const base = $("baseAudit").value;
    const budget = $("sizeAudit").value;
    const cue = $("modeAudit").selectedIndex; // 0 averages the three cues
    const scoresOf = (name) =>
      couponAudit.strategies[name][budget].iou.map((perCue) => (cue ? perCue[cue - 1] : average(perCue)));
    const edge = scoresOf("Boundary");
    const other = scoresOf(base);
    const gains = edge.map((score, i) => score - other[i]);
    const without = gains.map((_, i) => average(gains.filter((_, j) => j !== i)));
    const plain = (name) => name.replace("mm ", " mm plate, ").replace(/J.?$/, " J impact");
    return couponAudit.coupons.map((name, i) => [plain(name), edge[i], other[i], gains[i], without[i]]);
  }

  function drawAudit() {
    const base = $("baseAudit").value;
    const rows = compareCoupons();
    const gains = rows.map(([, , , gain]) => gain);
    const without = rows.map((entry) => entry[4]);
    const [low, high] = [Math.min(...without), Math.max(...without)];
    $("compAudit").textContent = base;
    $("auditSummary").textContent =
      `Average difference ${signed(average(gains))} IoU. Edge search scored higher on ` +
      `${gains.filter((gain) => gain > 0).length} of 6 coupons.`;
    $("auditTable").replaceChildren();
    for (const [name, edge, other, gain, rest] of rows) {
      addRow("auditTable", [name, edge.toFixed(3), other.toFixed(3), signed(gain), signed(rest)]);
      const cell = $("auditTable").lastElementChild.cells[3];
      const color = gain >= 0 ? "#d07f1f66" : "#3987e566";
      const width = Math.min(100, Math.abs(gain) * 250);
      cell.style.background = `linear-gradient(90deg,${color} ${width}%,transparent 0)`;
    }
    $("auditNote").textContent =
      `Leaving one coupon out gives ${signed(low)} to ${signed(high)}. ` +
      (low > 0
        ? "Edge search stays ahead whichever coupon is removed."
        : high < 0
          ? `${base} stays ahead whichever coupon is removed.`
          : "The lead depends on which coupons are used.");
  }

  function saveAudit() {
    const [base, budget, cue] = ["baseAudit", "sizeAudit", "modeAudit"].map((id) => $(id).value);
    const head =
      "budget,cue,comparison,coupon,edge_iou,baseline_iou,difference,leave_one_out_mean";
    const lines = compareCoupons().map(([name, ...numbers]) =>
      [budget, cue, base, `"${name}"`, ...numbers].join(","),
    );
    const url = URL.createObjectURL(new Blob([[head, ...lines].join("\r\n")], { type: "text/csv" }));
    download(`ARGUS-${base}-${budget}-${cue}.csv`, url);
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  for (const id of ["baseAudit", "modeAudit", "sizeAudit"]) $(id).onchange = drawAudit;
  $("auditDownload").onclick = saveAudit;
  drawAudit();

  for (const [id, name] of [["costGrid", "Grid"], ["costEdge", "Boundary"], ["costTrust", "Trust"]]) {
    $(id).textContent = average(travel[name]).toFixed(0) + " mm";
  }

  // The search that counts its own travel, at every budget. The first row carried the locked rule.
  $("awareText").textContent =
    `I then built a version that subtracts points for travel, tuned it on three other coupons and ` +
    `locked a pass rule. It gained ${signed(lockedTravel.gain.mean)} over the best grid with the ` +
    `same budget, but won on ${lockedTravel.gain.wins} of ${lockedTravel.gain.panels} coupons. The ` +
    `rule needed 5, so it ${travelTest.holds ? "passed" : "did not pass"}.`;
  for (const { cost, budget, aware, grid, gain, locked } of travelTest.cases) {
    addRow("awareTable", [
      `${cost} mm${locked ? ", locked test" : ""}`,
      `${budget.toFixed(0)} mm`,
      aware.toFixed(3),
      grid.toFixed(3),
      `${signed(gain.mean)} (${signed(gain.ci[0])} to ${signed(gain.ci[1])})`,
      `${gain.wins} of ${gain.panels}`,
    ]);
  }

  function drawDeadline() {
    const scenario = timeScenarios[$("delayTest").selectedIndex];
    const value = (key, digits) => Number(scenario[key]).toFixed(digits);
    $("timeTest").textContent =
      `In ${value("budget_s", 2)} seconds, edge search fits ${value("mean_queries", 1)} readings ` +
      `and reaches ${value("edge_iou", 3)} IoU. The grid reaches ${value("grid_iou", 3)}. Edge ` +
      `search leads on ${scenario.wins} of 6 coupons.`;
  }
  for (const { dwell_s } of timeScenarios) {
    $("delayTest").add(new Option(Number(dwell_s).toFixed(2) + " s"));
  }
  $("delayTest").onchange = drawDeadline;
  $("delayTest").selectedIndex = 2;
  drawDeadline();
}
