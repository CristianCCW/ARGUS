// Run Extra Trees in the browser on the test photographs and compare with the masks from Python.
// The work is split between several pages. PART and PARTS say which photographs are for this one.
async function check() {
  $("method").selectedIndex = 0;
  let changed = 0;
  let pixels = 0;
  let flagged = 0;
  const mine = vision.gallery.filter((_, i) => i % PARTS === PART);
  for (const [name] of mine) {
    await choosePhoto(name);
    const again = classify(gray);
    if (largestRegion(again.map((score) => +(score >= treeCut))) >= triage.cutoff) flagged++;
    again.forEach((score, i) => {
      changed += score >= treeCut !== scores[i] >= treeCut;
    });
    pixels += again.length;
  }
  report([changed, pixels, flagged].join("/"));
}
check().catch((error) => report(error));
