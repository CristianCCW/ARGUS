// Weld X-rays: how well the frozen surface network ranks them, and the simple baseline that beat it.
{
  const [, [missed, caught]] = xrResult.confusion;
  const falseAlarms = xrResult.confusion[0][1];
  $("xrAuc").textContent = xrResult.auc.toFixed(3);
  $("xrContrast").textContent = xrBase.contrast.toFixed(3);
  $("xrOthers").textContent =
    `Also tried: fine detail ${xrBase.detail.toFixed(3)}, brightness ${xrBase.brightness.toFixed(3)}`;
  const lead = xrFilms.contrast_minus_top;
  $("xrLead").textContent =
    `The images come from only ${xrFilms.films} films, so they are not independent. Resampling whole ` +
    `films puts the lead of contrast over the network between ${signed(lead[0])} and ${signed(lead[1])}.`;
  $("xrRecall").textContent = `${caught} of ${xrResult.positives}`;
  $("xrMiss").textContent = `${missed} missed, ${falseAlarms} false alarms`;
  for (const [name, [count, auc]] of Object.entries(xrResult.groups)) {
    addRow("xrTable", [name, count, auc.toFixed(3)]);
  }

  // The plot area inside the 1080 x 310 canvas.
  const [LEFT, TOP, WIDE, HIGH] = [78, 27, 940, 235];
  const xOf = (opened) => LEFT + (opened / xrResult.n) * WIDE;
  const yOf = (found) => TOP + HIGH - (found / xrResult.positives) * HIGH;

  function drawReview() {
    const g = ctx("xrChart");
    const share = +$("xrBudget").value;
    const [opened, found] = xrScores.find(([images]) => images * 100 >= share * xrResult.n);
    $("xrVal").textContent = share + "%";
    $("xrStats").textContent =
      `Open ${opened} images to find ${found} of ${xrResult.positives} defects ` +
      `(${percent(found / xrResult.positives)}). ${xrResult.positives - found} missed, ` +
      `${opened - found} clean images opened.`;

    g.clearRect(0, 0, 1080, 310);
    g.font = "18px system-ui";
    for (let tick = 0; tick <= 100; tick += 25) {
      const x = xOf((tick * xrResult.n) / 100);
      const y = yOf((tick * xrResult.positives) / 100);
      g.fillStyle = "#1d3a4e";
      g.fillRect(LEFT, y, WIDE, 1);
      g.fillRect(x, TOP, 1, HIGH);
      g.fillStyle = "#adc3d3";
      g.textAlign = "right";
      g.fillText(tick + "%", LEFT - 12, y + 6);
      g.textAlign = "center";
      g.fillText(tick + "%", x, 292);
    }
    g.lineWidth = 2;
    g.strokeStyle = "#8fa9ba";
    g.setLineDash([7, 8]);
    g.beginPath();
    g.moveTo(LEFT, TOP + HIGH);
    g.lineTo(LEFT + WIDE, TOP);
    g.stroke();
    g.setLineDash([]);
    g.strokeStyle = "#8fe6ff";
    g.lineWidth = 3;
    g.beginPath();
    g.moveTo(LEFT, TOP + HIGH);
    for (const [images, defects] of xrScores) g.lineTo(xOf(images), yOf(defects));
    g.stroke();
    g.fillStyle = "#ffb454";
    g.fillRect(xOf(opened) - 1, yOf(found), 2, TOP + HIGH - yOf(found));
    g.beginPath();
    g.arc(xOf(opened), yOf(found), 8, 0, 7);
    g.fill();
  }

  const review = (share) => {
    $("xrBudget").value = share;
    drawReview();
  };
  $("xrBudget").oninput = drawReview;
  for (const [id, share] of [["xr10", 10], ["xr25", 25], ["xr50", 50], ["xrAll", 100]]) {
    $(id).onclick = () => review(share);
  }
  $("xrChart").onclick = ({ offsetX, target }) =>
    review(Math.round((((offsetX * 1080) / target.clientWidth - LEFT) * 100) / WIDE));
  drawReview();
}
