// TESTS is a list of [cue mode, panel, strategy, readings, flagged cells] computed in Python.
$("simTab").click();
for (const [mode, panel, strategy, readings, flagged] of TESTS) {
  $("mode").value = mode;
  $("sample").selectedIndex = panel;
  $("policy").selectedIndex = strategy;
  selectPanel();
  setProbes(readings);
  if (+$("flags").textContent !== flagged) throw Error("Python mismatch");
}
$("reset").click();
$("map").click();
if (probeCount !== 1) throw Error("manual mode");
$("relief").click();
$("reveal").click();
$("labTab").click();
if ($("lab").hidden || !$("sim").hidden) throw Error("lab tab");
report("passed " + TESTS.length);
