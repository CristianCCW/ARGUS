// Lab recordings: how much ten repeats of one measurement vary, in two groups.
{
  const g = ctx("plot");
  const yOf = (deviation) => 142 - deviation * 106;
  g.font = "18px monospace";
  for (const deviation of [-1, 0, 1]) {
    g.fillStyle = "#9ab4c8";
    g.fillText(deviation + "%", 12, yOf(deviation) + 6);
    g.fillStyle = "#375165";
    g.fillRect(65, yOf(deviation), 920, 1);
  }
  data.repeat.forEach((amplitudes, group) => {
    const color = group ? "#ffbc66" : "#64ead3";
    const mean = average(amplitudes);
    const deviations = amplitudes.map((amplitude) => 100 * (amplitude / mean - 1));
    deviations.forEach((deviation, i) => {
      g.fillStyle = color;
      g.beginPath();
      g.arc(100 + i * 94 + group * 17, yOf(deviation), 7, 0, 7);
      g.fill();
      if (group === 0) g.fillText(i + 1, 100 + i * 94, 299);
    });
    const variation = Math.sqrt(deviations.reduce((sum, v) => sum + v * v, 0) / 9);
    $("cv").innerHTML +=
      `<p style="color:${color}">● Supports ${group ? "changed" : "unchanged"}` +
      ` · coefficient of variation ${variation.toFixed(3)}%</p>`;
  });
}
