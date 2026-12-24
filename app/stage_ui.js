// Controls of the aircraft stage: turning, diving, regions and the text beside them.

const press = (id, on) => $(id).setAttribute("aria-pressed", String(Boolean(on)));
const FRONT = [2.5, 0.36];

let turning = !calm;
let running = 0; // the requested animation frame, or 0
let before = 0;
const glides = {}; // movements in progress, by the part they move
let slow = { frames: 0, time: 0 };
let previewMarks = true;
let stageVisible = true;

const stageOpen = () => !$("air").hidden && !document.hidden && stageVisible;
const gliding = () => Object.keys(glides).length > 0;

/** Ask for another frame. Safe to call often. */
function wake() {
  if (!running && stageOpen()) running = requestAnimationFrame(drawStage);
}

function drawStage(now) {
  running = 0;
  if (!stageOpen()) return;
  const step = Math.min(60, now - before) / 1000;
  before = now;
  if (!calm) holo.time += step;
  if (turning) holo.yaw += step * 0.11 * (1 - 0.6 * holo.depth);
  for (const [part, glide] of Object.entries(glides)) {
    glide.start ??= now;
    const share = Math.min(1, (now - glide.start) / (1000 * glide.seconds));
    if (share === 1) delete glides[part];
    glide.move(share < 0.5 ? 4 * share ** 3 : 1 - (2 - 2 * share) ** 3 / 2);
  }
  placeCentre();
  drawHologram();
  placePins();
  watchSpeed(step);
  if (!calm) wake();
}

/** Lower the sharpness when frames take too long, so that phones stay smooth. */
function watchSpeed(step) {
  if (calm || holo.flat) return;
  slow.frames++;
  slow.time += step;
  if (slow.frames < 45) return;
  if (slow.time / slow.frames > 0.024 && level < LEVELS.length - 1) level++;
  slow = { frames: 0, time: 0 };
}

/**
 * Run a movement from 0 to 1, or jump to its end when motion is unwanted. A new movement replaces
 * only an older one of the same part, so diving does not stop the aircraft from forming.
 */
function animate(part, seconds, move) {
  if (calm) move(1);
  else glides[part] = { move, seconds };
  wake();
}

let room = null; // free areas of the stage, measured when the layout changes

/** Middle of the space left free by the text, the slider and the panel, on the -1 to 1 scale. */
function measureRoom() {
  const [stage, intro, caption, diver, panel] = ["stage", "intro", "caption", "diver", "instrument"].map($);
  const [wide, high] = [stage.clientWidth, stage.clientHeight];
  if (!wide) return;
  const beside = getComputedStyle(panel).position === "absolute";
  const middle = (left, right, top, bottom) => [(left + right) / wide - 1, 1 - (top + bottom) / high];
  const right = beside ? panel.offsetLeft : wide;
  room = {
    far: beside
      ? middle(intro.offsetWidth, right, 0, diver.offsetTop + 30)
      : middle(0, wide, intro.offsetTop + intro.offsetHeight, diver.offsetTop + 10),
    near: middle(
      beside && holo.flat ? caption.offsetLeft + caption.offsetWidth : 0,
      right,
      0,
      beside ? diver.offsetTop : caption.offsetTop,
    ),
  };
}

/** Keep the aircraft, and later the scan, in the free part of the stage. */
function placeCentre() {
  if (!room) measureRoom();
  if (!room) return;
  const follow = smoothstep(0, 0.22, holo.depth);
  holo.centre = room.far.map((v, k) => v + (room.near[k] - v) * follow);
}

// ---- Regions ----

const pins = ZONES.map(({ name }, index) => {
  const pin = document.createElement("button");
  pin.innerHTML = `<i></i><span>${name}</span>`;
  pin.onclick = () => chooseZone(index);
  pin.onpointerenter = () => hoverZone(index);
  pin.onpointerleave = () => hoverZone(-1);
  $("pins").append(pin);
  const button = document.createElement("button");
  button.textContent = name;
  button.onclick = () => chooseZone(index);
  $("regions").append(button);
  return { pin, button };
});

function placePins() {
  const view = camera();
  const shown = holo.depth < 0.2 && holo.form < 0.3;
  $("pins").hidden = !shown;
  if (!shown) return;
  const ratio = stageCanvas.width / stageCanvas.clientWidth;
  const named = []; // places that already hold a name
  const order = [...pins.keys()].sort((a, b) => (b === holo.chosen) - (a === holo.chosen));
  for (const index of order) {
    const { pin } = pins[index];
    const point = projectPoint(ZONES[index].at, index, view);
    pin.hidden = !point || (holo.alone && index !== holo.chosen);
    if (pin.hidden) continue;
    const [x, y] = [point[0] / ratio, point[1] / ratio];
    const crowded = named.some(([a, b]) => Math.abs(a - x) < 125 && Math.abs(b - y) < 22);
    if (!crowded) named.push([x, y]);
    pin.classList.toggle("crowded", crowded);
    pin.style.transform = `translate(${x}px,${y}px)`;
  }
}

function hoverZone(index) {
  if (holo.hover === index) return;
  holo.hover = index;
  wake();
}

/** Select a region and show its sample photograph with the network's marks. */
async function chooseZone(index) {
  holo.chosen = index;
  const { name, sample } = ZONES[index];
  $("zone").textContent = name;
  pins.forEach(({ pin, button }, i) => {
    pin.classList.toggle("on", i === index);
    button.setAttribute("aria-pressed", String(i === index));
  });
  describeDepth();
  wake();

  const pictures = zonePhotos[sample].map((picture) => decodePhoto(PNG + picture));
  const [pixels, marks] = await Promise.all(pictures);
  if (holo.chosen !== index) return;
  const mask = marks.map((score) => +(score >= bench.cut));
  const g = ctx("preview");
  const image = g.createImageData(160, 400);
  pixels.forEach((value, i) => {
    image.data.set(previewMarks && mask[i] ? [...MINT, 255] : [value, value, value, 255], i * 4);
  });
  g.putImageData(image, 0, 0);
  $("linked").textContent =
    `Sample photo ${sample}. The largest area the network marks is ${largestRegion(mask)} pixels.`;
}

// ---- Diving ----

const DEPTHS = [
  () => ["", ""],
  () => [
    `${ZONES[holo.chosen].name}, skin`,
    "On many newer airliners the skin is a stack of carbon-fiber plies, cured into one thin sheet.",
  ],
  () => [
    "Inside the skin",
    "An impact can split plies apart while the surface looks fine. This stack is a drawing, " +
      "eight plies with fibers at 0, 45 and 90 degrees.",
  ],
  () => {
    const demo = scans.demos[typicalCoupon];
    const [plate, impact] = demo.coupon.split(" ");
    const { Boundary, Grid } = scans.check;
    return [
      "Real damage in a lab coupon",
      `Measured ultrasound, ${plate.replace("mm", " mm")} plate, ${parseFloat(impact)} J impact. ` +
        `${holo.flat ? "White cells were read" : "Tall blocks lost the echo"}. Pink is the damage in a ` +
        "separate scan, green is what edge " +
        `search maps from ${holo.readings} of 256 readings. After 24 it overlaps ` +
        `${Boundary[typicalCoupon].toFixed(2)}, a regular grid ${Grid[typicalCoupon].toFixed(2)}.`,
    ];
  },
];
const stopAt = () => Math.round(3 * holo.depth);

function describeDepth() {
  const stop = stopAt();
  const [title, text] = DEPTHS[stop]();
  $("captionTitle").textContent = title;
  $("captionText").textContent = text;
  $("captionMore").hidden = stop !== 3;
  $("stage").dataset.stop = stop;
  $("depth").setAttribute("aria-valuetext", $("stops").children[stop].textContent);
  [...$("stops").children].forEach((button, i) => button.classList.toggle("on", i === stop));
  room = null;
}

let probeTimer = 0;

/** Play the readings one by one once the scan is in view. */
function playReadings(from = 0) {
  clearInterval(probeTimer);
  holo.readings = calm ? 24 : from;
  if (calm) return;
  probeTimer = setInterval(() => {
    if (holo.readings < 24) holo.readings++;
    else clearInterval(probeTimer);
    describeDepth();
    wake();
  }, 260);
}

function setDepth(value) {
  const was = stopAt();
  holo.depth = Math.max(0, Math.min(1, value));
  $("depth").value = 100 * holo.depth;
  $("stage").style.setProperty("--warm", smoothstep(0.5, 1, holo.depth).toFixed(3));
  if (stopAt() !== was) {
    if (stopAt() === 3) playReadings();
    describeDepth();
  }
  wake();
}

function diveTo(value) {
  const from = holo.depth;
  const seconds = 0.9 + 2.2 * Math.abs(value - from);
  animate("depth", seconds, (share) => setDepth(from + (value - from) * share));
}

$("depth").oninput = () => {
  delete glides.depth;
  setDepth($("depth").value / 100);
};
for (const button of $("stops").children) button.onclick = () => diveTo(button.dataset.depth / 100);
$("diveIn").onclick = () => diveTo(1);
$("toResults").onclick = () => show("homeTab");
$("captionMore").onclick = () => {
  const { coupon, cue } = scans.demos[typicalCoupon];
  $("usCoupon").value = coupon;
  $("usCue").value = cue;
  $("usKind").value = "Boundary";
  scanCount = 24;
  show("scanTab");
};

// ---- View buttons ----

function setTurning(on) {
  turning = on;
  press("turn", on);
  wake();
}

/** The user takes over the view. */
function stopTurning() {
  delete glides.view;
  setTurning(false);
}

function lookFrom(yaw, pitch) {
  setTurning(false);
  const from = [holo.yaw, holo.pitch];
  // Take the short way round.
  const target = from[0] + Math.atan2(Math.sin(yaw - from[0]), Math.cos(yaw - from[0]));
  animate("view", 0.9, (share) => {
    holo.yaw = from[0] + (target - from[0]) * share;
    holo.pitch = from[1] + (pitch - from[1]) * share;
    holo.pan = holo.pan.map((v) => v * (1 - share));
  });
}

function explode(on) {
  const from = holo.split;
  press("explode", on);
  animate("split", 0.9, (share) => {
    holo.split = from + (on - from) * share;
  });
}

function enlarge(on) {
  document.body.classList.toggle("enlarged", on);
  press("fullscreen", on);
  wake();
}

$("viewFront").onclick = () => lookFrom(...FRONT);
$("viewTop").onclick = () => lookFrom(Math.PI, 1.55);
$("viewSide").onclick = () => lookFrom(Math.PI / 2, 0.06);
$("turn").onclick = () => setTurning(!turning);
$("explode").onclick = () => explode(+($("explode").getAttribute("aria-pressed") !== "true"));
for (const [id, key] of [["cutaway", "cut"], ["wires", "wire"], ["isolate", "alone"]]) {
  $(id).onclick = () => {
    holo[key] = !holo[key];
    press(id, holo[key]);
    wake();
  };
}
$("fullscreen").onclick = () => enlarge(!document.body.classList.contains("enlarged"));
$("resetView").onclick = () => {
  Object.assign(holo, { cut: false, wire: false, alone: false, split: 0 });
  for (const id of ["cutaway", "wires", "isolate", "explode"]) press(id, false);
  delete glides.split;
  delete glides.depth;
  setDepth(0);
  lookFrom(...FRONT);
};
$("maskToggle").onclick = () => {
  previewMarks = !previewMarks;
  press("maskToggle", previewMarks);
  chooseZone(holo.chosen);
};
$("inspect").onclick = () => {
  $("method").selectedIndex = 1;
  show("visionTab");
  choosePhoto(ZONES[holo.chosen].sample);
};

// ---- Mouse, touch and keyboard ----

const fingers = new Map();
let grab = null;

const spread = () => {
  const [a, b] = fingers.values();
  return Math.max(2, Math.hypot(a.x - b.x, a.y - b.y));
};
const canvasPoint = (event) => {
  const box = stageCanvas.getBoundingClientRect();
  const ratio = stageCanvas.width / box.width;
  return [(event.clientX - box.left) * ratio, (event.clientY - box.top) * ratio];
};

/** Remember the view at the start of a drag or pinch. */
function hold({ x, y }, slide = false, tap = false) {
  const { yaw, pitch, pan, depth } = holo;
  grab = { x, y, yaw, pitch, pan, depth, slide, tap, apart: fingers.size > 1 ? spread() : 0, moved: false };
}

stageCanvas.onpointerdown = (event) => {
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  stageCanvas.setPointerCapture(event.pointerId);
  const slide = event.shiftKey || event.button === 2;
  hold(fingers.get(event.pointerId), slide, event.button === 0 && fingers.size === 1);
};
stageCanvas.onpointermove = (event) => {
  if (!grab || !fingers.has(event.pointerId)) {
    if (event.pointerType === "mouse" && holo.depth < 0.35 && !gliding()) {
      hoverZone(zoneAt(...canvasPoint(event)));
      stageCanvas.style.cursor = holo.hover < 0 ? "grab" : "pointer";
    }
    return;
  }
  fingers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (fingers.size > 1) {
    delete glides.depth;
    setDepth(grab.depth + Math.log(spread() / grab.apart) / DIVE[3]);
    return;
  }
  const [dx, dy] = [event.clientX - grab.x, event.clientY - grab.y];
  if (!grab.moved && Math.hypot(dx, dy) < 5) return;
  if (!grab.moved) stopTurning();
  grab.moved = true;
  if (grab.slide) {
    const unit = 2 / stageCanvas.clientHeight;
    holo.pan = [grab.pan[0] + dx * unit, grab.pan[1] - dy * unit];
  } else {
    holo.yaw = grab.yaw + dx * 0.008;
    holo.pitch = Math.max(-1.55, Math.min(1.55, grab.pitch + dy * 0.008));
  }
  wake();
};
const letGo = (event) => {
  if (event.type === "pointerup" && grab?.tap && !grab.moved && holo.depth < 0.35) {
    const zone = zoneAt(...canvasPoint(event));
    if (zone >= 0) chooseZone(zone);
  }
  fingers.delete(event.pointerId);
  const [left] = fingers.values(); // after a pinch, the other finger can go on turning
  if (left) hold(left);
  else grab = null;
};
stageCanvas.onpointerup = stageCanvas.onpointercancel = letGo;
stageCanvas.onpointerleave = () => hoverZone(-1);
stageCanvas.oncontextmenu = (event) => event.preventDefault();
stageCanvas.ondblclick = () => diveTo(holo.depth < 0.9 ? Math.min(1, (stopAt() + 1) / 3) : 0);
stageCanvas.addEventListener(
  "wheel",
  (event) => {
    const end = event.deltaY > 0 ? 0 : 1;
    if (holo.depth === end && !glides.depth) return; // nothing left to zoom, so scroll the page
    event.preventDefault();
    delete glides.depth;
    setDepth(holo.depth - event.deltaY * 0.0006);
  },
  { passive: false },
);
stageCanvas.onkeydown = (event) => {
  const { key } = event;
  if (event.ctrlKey || event.metaKey || event.altKey) return; // a browser shortcut
  if (/^[1-6]$/.test(key)) chooseZone(key - 1);
  else if (key === "+" || key === "=") diveTo(Math.min(1, holo.depth + 0.17));
  else if (key === "-") diveTo(Math.max(0, holo.depth - 0.17));
  else if (key.startsWith("Arrow")) {
    event.preventDefault();
    stopTurning();
    holo.yaw += 0.14 * ((key === "ArrowRight") - (key === "ArrowLeft"));
    const tilt = 0.12 * ((key === "ArrowUp") - (key === "ArrowDown"));
    holo.pitch = Math.max(-1.55, Math.min(1.55, holo.pitch + tilt));
    wake();
  }
};
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") enlarge(false);
});
document.addEventListener("visibilitychange", wake);
new ResizeObserver(() => {
  room = null;
  wake();
}).observe($("stage"));
new IntersectionObserver(([entry]) => {
  stageVisible = entry.isIntersecting;
  wake();
}).observe($("stage"));

leaving.push(() => {
  for (const part in glides) {
    glides[part].move(1);
    delete glides[part];
  }
  clearInterval(probeTimer);
  document.body.classList.remove("enlarged");
  press("fullscreen", false);
});

press("turn", turning);
describeDepth();
let arrived = false;
opened.airTab = () => {
  if (!arrived) {
    holo.form = calm ? 0 : 1;
    animate("form", 1.9, (share) => {
      holo.form = 1 - share;
    });
  }
  arrived = true;
  if (stopAt() === 3 && holo.readings < 24) playReadings(holo.readings);
  chooseZone(holo.chosen);
};
