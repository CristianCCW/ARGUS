// One table drives the navigation: button id, then the section it shows.
const views = {
  airTab: "air",
  homeTab: "home",
  scanTab: "scanLab",
  dentTab: "dentLab",
  visionTab: "visionLab",
  xrayTab: "xlab",
  simTab: "sim",
  labTab: "lab",
};

const opened = {}; // work to do when a tab opens, by button id
const leaving = []; // work to do whenever the tab changes, such as stopping an animation
const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;

/** The tab named in the address, such as #/scanLab, or the aircraft. */
const linkedTab = () =>
  Object.keys(views).find((tab) => "#/" + views[tab] === location.hash) ?? "airTab";

function show(tab) {
  for (const stop of leaving) stop();
  for (const [button, view] of Object.entries(views)) {
    const active = button === tab;
    $(view).hidden = !active;
    $(button).classList.toggle("on", active);
    if (active) $(button).setAttribute("aria-current", "page");
    else $(button).removeAttribute("aria-current");
  }
  document.body.dataset.tab = tab;
  $(tab).scrollIntoView({ block: "nearest", inline: "center" });
  scrollTo(0, 0);
  if (tab !== linkedTab()) location.hash = "#/" + views[tab]; // so that the Back button works
  opened[tab]?.();
}

for (const tab in views) $(tab).onclick = () => show(tab);
$("brand").onclick = () => show("airTab");
addEventListener("hashchange", () => {
  if (linkedTab() !== document.body.dataset.tab) show(linkedTab());
});
