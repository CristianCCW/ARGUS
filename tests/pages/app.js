// Walk through every tab. EXPECT holds the U-Net overlap on one photograph and the largest false
// alarm of each model, all computed from the saved results in Python.
const need = (ok, what) => {
  if (!ok) throw Error(what);
};
const shown = () =>
  Object.values(views)
    .filter((id) => !$(id).hidden)
    .join();

async function check() {
  need(shown() === "air", "opens on " + shown());
  for (const [tab, view] of Object.entries(views)) {
    $(tab).click();
    need(shown() === view, `${tab} shows ${shown()}`);
  }

  // Aircraft: every control redraws the stage, the dive ends on the scan, and regions can be hit.
  $("airTab").click();
  const redraws = (what) => {
    const before = holo.frames;
    placeCentre();
    drawHologram();
    need(holo.frames > before, "no redraw after " + what);
  };
  for (const id of ["cutaway", "wires", "explode", "isolate", "fullscreen"]) {
    $(id).click();
    need($(id).getAttribute("aria-pressed") === "true", id + " on");
    redraws(id);
    $(id).click();
    need($(id).getAttribute("aria-pressed") === "false", id + " off");
  }
  for (const button of $("stops").children) {
    button.click();
    need(holo.depth === button.dataset.depth / 100, "dive to " + button.textContent);
    redraws(button.textContent);
  }
  need($("captionText").textContent.includes("24 of 256"), "scan caption");
  $("captionMore").click();
  need(shown() === "scanLab", "replay button");
  need(+$("usIou").textContent === +scans.check.Boundary[typicalCoupon].toFixed(3), "same coupon");
  $("airTab").click();
  $("resetView").click();
  need(holo.depth === 0 && !holo.cut && holo.split === 0, "reset");
  placeCentre();
  drawHologram();
  for (const zone of [LEFT_WING, FUSELAGE]) {
    const [x, y] = projectPoint(ZONES[zone].at, zone);
    need(zoneAt(x, y) === zone, "picking " + ZONES[zone].name);
  }
  need(ZONES.every(({ sample }) => zonePhotos[sample]), "a photograph for every region");

  // Zooming or turning while the aircraft forms must not leave it unformed.
  holo.form = 1;
  glides.form = { seconds: 1, move: (share) => (holo.form = 1 - share) };
  drawStage(1000);
  stageCanvas.dispatchEvent(new WheelEvent("wheel", { deltaY: -9, cancelable: true }));
  $("viewFront").click();
  drawStage(1500);
  need(holo.form > 0 && holo.form < 1 && holo.depth > 0, "forming and zooming together");
  drawStage(2100);
  need(holo.form === 0 && !gliding(), "aircraft formed");
  setDepth(0);
  const zoomOut = new WheelEvent("wheel", { deltaY: 9, cancelable: true });
  need(stageCanvas.dispatchEvent(zoomOut), "the page scrolls when there is nothing left to zoom");

  // Links and the Back button open their tab.
  location.hash = "#/dentLab";
  await new Promise((done) => addEventListener("hashchange", done, { once: true }));
  need(shown() === "dentLab", "link opens " + shown());
  $("airTab").click();
  need(location.hash === "#/air", "address of the tab");

  // Ask ARGUS answers its own questions from the saved results, and admits what it does not know.
  $("askOpen").click();
  for (const button of [...$("askMore").children]) {
    button.click();
    const [title, answer] = $("askAnswer").children;
    need(title.textContent === button.textContent, "topic " + button.textContent);
    need(!/undefined|NaN/.test(answer.textContent), "answer " + answer.textContent);
  }
  const answerTo = (question) => {
    $("askText").value = question;
    $("askForm").requestSubmit();
    return $("askAnswer").textContent;
  };
  need(answerTo("does the edge search beat the grid").includes("0.689"), "grid answer");
  need(answerTo("can I use it on a real plane").includes("never inspected"), "safety answer");
  need(answerTo("how good on glass panels").includes("9 of 9"), "glass answer");
  need(answerTo("how far does it travel").includes("4 of 6"), "travel answer");
  need(answerTo("what is argus").includes("research prototype"), "first question");
  need(answerTo("Is this real data?").includes("public research data"), "data answer");
  need(answerTo("how accurate is it").includes("0.689"), "score answer");
  need(answerTo("what are its weaknesses").includes("Unsettled"), "plural words");
  need(answerTo("zebra").includes("no saved answer"), "unknown question");
  need(answerTo("").includes("no saved answer"), "empty question");
  $("askClose").click();

  // Results: the counts match the list, and nothing is missing.
  need($("findings").children.length === findings().length, "findings");
  need(!/undefined|NaN/.test($("home").textContent), "a number is missing on Results");

  $("xrayTab").click();
  $("xrAll").click();
  need($("xrStats").textContent.includes("1843 of 1843"), "review capacity");
  $("xr10").click();
  need($("xrVal").textContent === "10%", "review control");
  need($("xrContrast").textContent === "0.925", "simple baseline");
  need($("xrLead").textContent.includes("28 films"), "films");

  // Surface AI: the explanation adds up to the score, and both models can run live.
  $("visionTab").click();
  $("method").selectedIndex = 0;
  await choosePhoto("kos40/Part5.jpg");
  const peak = scores.indexOf(Math.max(...scores));
  need(Math.abs(explainAt(peak) - scores[peak] / 255) < 0.0021, "tree explanation");
  need(FALSE_ALARM.trees === EXPECT.falseAlarm.forest, "tree false alarm");
  need(FALSE_ALARM.net === EXPECT.falseAlarm.unet, "U-Net false alarm");
  $("airTab").click();
  await chooseZone(2);
  $("viewTop").click();
  $("inspect").click();
  need(shown() === "visionLab" && $("photo").value === ZONES[2].sample, "aircraft region");
  $("method").selectedIndex = 1;
  await choosePhoto("kos40/Part5.jpg");
  $("rerun").click();
  need($("overlap").textContent === EXPECT.overlap, "U-Net overlap " + $("overlap").textContent);

  // Every saved U-Net mask against its annotation. All images are decoded at once, because
  // headless Chrome can close the page during a pause between images.
  const pairs = await Promise.all(
    vision.gallery.map(([name, , annotation]) =>
      Promise.all([neural[name], annotation].map((picture) => decodePhoto(PNG + picture))),
    ),
  );
  let [tp, fp, fn] = [0, 0, 0];
  for (const [prediction, annotation] of pairs) {
    truth = annotation;
    const counts = compareMasks(prediction.map((score) => +(score >= bench.cut)));
    tp += counts[0];
    fp += counts[1];
    fn += counts[2];
  }

  // Real ultrasound: every map scores the same as in Python.
  $("scanTab").click();
  need($("auditSummary").textContent.includes("+0.102"), "coupon difference");
  need($("auditTable").rows.length === 6, "independent units");
  need($("awareText").textContent.includes("+0.044"), "travel-aware gain");
  need($("awareText").textContent.includes("did not pass"), "travel-aware verdict");
  need($("awareTable").rows.length === 10, "travel budgets");
  need($("timeTest").textContent.includes("0.560"), "time comparison");
  $("delayTest").selectedIndex = 3;
  $("delayTest").onchange();
  need($("timeTest").textContent.includes("0.616"), "delay change");
  need(routeLength([]) === 0 && routeLength([0, 3, 67]) === 14, "travel on grid");
  need(routeLength(probePath("Grid", 0, 24)) > 128, "grid resets counted");
  for (const id of ["baseAudit", "modeAudit", "sizeAudit"]) {
    const menu = $(id);
    const old = menu.selectedIndex;
    for (let i = 0; i < menu.options.length; i++) {
      menu.selectedIndex = i;
      menu.onchange();
      need(!$("auditTable").textContent.includes("NaN"), "invalid summary");
    }
    menu.selectedIndex = old;
    menu.onchange();
  }
  for (const kind in scans.paths) {
    scans.demos.forEach((demo, k) => {
      const mean = predictMap(demo.e, probePath(kind, k, 24));
      const overlap = scanOverlap(mean.map((value) => value >= scans.mapper.cut), demo.y);
      need(Math.abs(overlap - scans.check[kind][k]) < 2e-6, `scan map ${kind} ${k}`);
    });
  }
  // Glass panels: the replay gives the scores saved by Python.
  glassView.demos.forEach((demo, k) => {
    $("laminates").children[k].click();
    for (const [kind, path] of [["Grid", glassView.grid[24]], ["Boundary", demo.path.slice(0, 24)]]) {
      const mask = predictMap(demo.e, path).map((value) => value >= scans.mapper.cut);
      need(Math.abs(scanOverlap(mask, demo.y) - demo.check[kind]) < 2e-6, `glass ${demo.name} ${kind}`);
    }
    need($("glassEdgeIou").textContent === demo.check.Boundary.toFixed(2), "glass score on screen");
  });
  need($("glassText").textContent.includes("+0.040"), "glass gain");
  const rowOf = $("glassPlot").querySelectorAll("g[role]")[2];
  rowOf.dispatchEvent(new KeyboardEvent("keydown", { key: " ", bubbles: true }));
  need(rowOf.classList.contains("on"), "space bar picks a panel");
  for (const id of ["usStep", "usPlay", "usPlay"]) $(id).click();
  need($("usCount").textContent === "25 / 48", "scan controls");

  $("dentTab").click();
  const coupon = dents.demo.find((dent) => dent.name === $("dnCoupon").value);
  need($("dnTrue").textContent === coupon.true.toFixed(1) + " mm", "dent radius");
  need($("dnRows").children.length === 2, "dent table");
  report([tp, fp, fn].join("/"));
}
check().catch((error) => report(error));
