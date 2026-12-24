// Shape of the airframe hologram. An illustrative twin-engine jet, not a real type.
// Units are arbitrary: x runs along the wings, y from nose to tail, z up.

const ZONES = [
  { name: "Fuselage", sample: "kos40/Part5.jpg", at: [0, -3.6, 0.88], apart: [0, 0, 0.9] },
  { name: "Left wing", sample: "kos50/Part4.jpg", at: [-3.9, 1.15, 0.1], apart: [-2, 0, 0] },
  { name: "Right wing", sample: "kos05/Part1.jpg", at: [3.9, 1.15, 0.1], apart: [2, 0, 0] },
  { name: "Tail", sample: "kos15/Part3.jpg", at: [1.75, 6.9, 0.72], apart: [0, 1.4, 1] },
  { name: "Left engine", sample: "kos10/Part3.jpg", at: [-2.9, -1.7, -0.33], apart: [-0.7, -1.4, -1.8] },
  { name: "Right engine", sample: "kos05/Part5.jpg", at: [2.9, -1.7, -0.33], apart: [0.7, -1.4, -1.8] },
];
const [FUSELAGE, LEFT_WING, RIGHT_WING, TAIL, LEFT_ENGINE, RIGHT_ENGINE] = ZONES.keys();
const FAN = 2; // a zone number raised by this marks fan blades, which the renderer spins

// Each list holds position (3), normal (3) and zone (1) for every corner.
const skin = []; // triangles
const outline = []; // line pairs on the surface
const frames = []; // line pairs of the inner structure, shown by the cutaway

const minus = (a, b) => a.map((v, k) => v - b[k]);
const between = (a, b, t) => a.map((v, k) => v + (b[k] - v) * t);

function unitCross(a, b) {
  const c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const size = Math.hypot(...c) || 1;
  return c.map((v) => v / size);
}

function addLine(list, zone, a, b, normal = [0, 0, 1]) {
  list.push(...a, ...normal, zone, ...b, ...normal, zone);
}

function addLoop(list, zone, points, normal) {
  points.forEach((point, i) => addLine(list, zone, point, points[(i + 1) % points.length], normal));
}

/** Skin a stack of closed rings with equal numbers of points, and draw some rings and sides as lines. */
function loft(zone, rings, ringStep, sideStep) {
  const sides = rings[0].length;
  const normals = rings.map((ring, r) => {
    const [before, after] = [rings[Math.max(0, r - 1)], rings[Math.min(rings.length - 1, r + 1)]];
    return ring.map((_, s) =>
      unitCross(
        minus(ring[(s + 1) % sides], ring[(s + sides - 1) % sides]),
        minus(after[s], before[s]),
      ),
    );
  });
  const corner = (r, s) => [...rings[r][s % sides], ...normals[r][s % sides], zone];
  for (let r = 0; r < rings.length; r++) {
    for (let s = 0; s < sides; s++) {
      if (r % ringStep === 0 || r === rings.length - 1) outline.push(...corner(r, s), ...corner(r, s + 1));
      if (r + 1 === rings.length) continue;
      const [a, b, c, d] = [corner(r, s), corner(r, s + 1), corner(r + 1, s + 1), corner(r + 1, s)];
      skin.push(...a, ...b, ...c, ...a, ...c, ...d);
      if (s % sideStep === 0) outline.push(...a, ...d);
    }
  }
}

/** Points of a circle around the y axis. */
const circle = (x, y, z, radius, sides) =>
  Array.from({ length: sides }, (_, i) => {
    const angle = (2 * Math.PI * i) / sides;
    return [x + radius * Math.cos(angle), y, z + radius * Math.sin(angle)];
  });

/** Half thickness of a symmetric airfoil at a share t of its chord. */
const airfoil = (t, thickness) =>
  5 *
  thickness *
  (0.2969 * Math.sqrt(t) - 0.126 * t - 0.3516 * t ** 2 + 0.2843 * t ** 3 - 0.1036 * t ** 4);

/** One airfoil ring. A station is [x, leading edge, z, chord, thickness, tilt]. */
function wingRing([x, y, z, chord, thickness, tilt], side, points = 28) {
  return Array.from({ length: points }, (_, i) => {
    const angle = (2 * Math.PI * i) / points;
    const t = (1 + Math.cos(angle)) / 2;
    const up = Math.sign(Math.sin(angle)) * airfoil(t, thickness) * chord;
    return [side * (x - up * Math.sin(tilt)), y + t * chord, z + up * Math.cos(tilt)];
  });
}

/** Fill in stations between the given ones. */
function refine(stations, steps) {
  const out = [];
  for (let k = 1; k < stations.length; k++) {
    for (let i = 0; i < steps; i++) out.push(between(stations[k - 1], stations[k], i / steps));
  }
  return [...out, stations.at(-1)];
}

function addWingLike(zone, side, stations, steps, ribs) {
  const fine = refine(stations, steps);
  loft(
    zone,
    fine.map((station) => wingRing(station, side)),
    3,
    7,
  );
  if (!ribs) return;
  const inner = refine(stations, ribs).map(([x, y, z, chord, thickness, tilt]) => [
    x, y + 0.04 * chord, z, 0.86 * chord, thickness, tilt,
  ]);
  for (const station of inner) addLoop(frames, zone, wingRing(station, side, 20));
  for (const share of [0.18, 0.72]) {
    const spar = inner.map(([x, y, z, chord, thickness]) => {
      const up = airfoil(share, thickness) * chord;
      return [z + up, z - up].map((height) => [side * x, y + share * chord, height]);
    });
    spar.forEach(([top, bottom], k) => {
      addLine(frames, zone, top, bottom);
      if (k) [top, bottom].forEach((point, i) => addLine(frames, zone, spar[k - 1][i], point));
    });
  }
}

function addFuselage() {
  const radiusAt = (y) => {
    if (y < -5.4) return 0.9 * Math.sqrt(Math.max(0, 1 - ((y + 5.4) / 2.65) ** 2));
    return y < 3 ? 0.9 : 0.9 * (1 - ((y - 3) / 5.1) ** 1.8) + 0.03;
  };
  const heightAt = (y) => (y < -5.4 ? -0.055 * (y + 5.4) ** 2 : y < 3 ? 0 : 0.021 * (y - 3) ** 2);
  const ends = [-8.04, -8, -7.92, -7.8, -7.6];
  const stops = [...ends, ...Array.from({ length: 50 }, (_, i) => -7.3 + (i * 15.35) / 49)];
  loft(
    FUSELAGE,
    stops.map((y) => circle(0, y, heightAt(y), Math.max(0.012, radiusAt(y)), 40)),
    3,
    5,
  );
  for (let y = -7; y < 7.6; y += 0.46) {
    addLoop(frames, FUSELAGE, circle(0, y, heightAt(y), 0.93 * radiusAt(y), 28));
  }
  for (const x of [-0.5, 0, 0.5]) addLine(frames, FUSELAGE, [x, -6.4, -0.3], [x, 4.6, -0.3]);

  const onSkin = (side, y, angle) => [
    side * 1.004 * radiusAt(y) * Math.cos(angle),
    y,
    heightAt(y) + 1.004 * radiusAt(y) * Math.sin(angle),
  ];
  const patch = (side, y, length, low, high) =>
    addLoop(
      outline,
      FUSELAGE,
      [[y, low], [y + length, low], [y + length, high], [y, high]].map(([v, a]) => onSkin(side, v, a)),
      [side, 0, 0],
    );
  for (const side of [-1, 1]) {
    for (let k = 0; k < 27; k++) patch(side, -4.9 + k * 0.31, 0.13, 0.2, 0.4);
    for (const y of [-5.65, 3.75]) patch(side, y, 0.42, -0.45, 0.62);
    patch(side, -7.02, 0.4, 0.62, 0.95);
    patch(side, -7.1, 0.34, 0.99, 1.45);
  }
}

function addEngine(zone, side) {
  const [x, z] = [side * 2.9, -0.98];
  const shell = [[-2.6, 0.45], [-2.78, 0.5], [-2.84, 0.55], [-2.76, 0.61], [-2.5, 0.66], [-2, 0.68]];
  shell.push([-1.4, 0.65], [-0.8, 0.56], [-0.3, 0.45]);
  loft(zone, shell.map(([y, radius]) => circle(x, y, z, radius, 36)), 2, 6);
  const core = [[-0.5, 0.32], [-0.1, 0.27], [0.15, 0.2], [0.45, 0.03]];
  loft(zone, core.map(([y, radius]) => circle(x, y, z, radius, 24)), 1, 6);
  loft(zone, [[-2.75, 0.01], [-2.62, 0.09], [-2.5, 0.14]].map(([y, r]) => circle(x, y, z, r, 16)), 1, 4);
  for (let k = 0; k < 22; k++) {
    const angle = (2 * Math.PI * k) / 22;
    const blade = (radius, twist, y) => [
      x + radius * Math.cos(angle + twist), y, z + radius * Math.sin(angle + twist),
    ];
    addLine(outline, zone + FAN, blade(0.13, 0, -2.5), blade(0.3, 0.07, -2.47), [0, -1, 0]);
    addLine(outline, zone + FAN, blade(0.3, 0.07, -2.47), blade(0.44, 0.2, -2.42), [0, -1, 0]);
  }
  const pylon = (y, low, high) => [low, high].map((height) => [x, y, height]);
  const [front, back] = [pylon(-2, -0.33, -0.27), pylon(0.35, -0.72, -0.2)];
  addLoop(outline, zone, [front[1], back[1], back[0], front[0]], [side, 0, 0]);
  for (const [y, radius] of [[-2.2, 0.42], [-1.9, 0.38], [-1.6, 0.33], [-1.3, 0.3], [-1, 0.34], [-0.7, 0.38]]) {
    addLoop(frames, zone, circle(x, y, z, radius, 22));
  }
  addLine(frames, zone, [x, -2.6, z], [x, 0.3, z]);
}

function buildAirframe() {
  addFuselage();
  const wing = [
    [0.55, -2.4, -0.42, 4.75, 0.14, 0],
    [1.4, -1.72, -0.36, 3.85, 0.13, 0],
    [2.9, -0.7, -0.2, 2.75, 0.12, 0],
    [5, 0.72, 0.06, 1.98, 0.11, 0],
    [7.4, 2.35, 0.4, 1.2, 0.1, 0.06],
    [7.95, 2.76, 0.52, 0.98, 0.09, 0.6],
    [8.2, 3.12, 0.84, 0.78, 0.08, 1.2],
    [8.32, 3.66, 1.5, 0.42, 0.075, 1.35],
  ];
  const stabilizer = [
    [0.2, 5.55, 0.42, 1.95, 0.1, 0],
    [3.15, 7.15, 0.78, 0.85, 0.09, 0],
  ];
  for (const side of [-1, 1]) {
    addWingLike(side < 0 ? LEFT_WING : RIGHT_WING, side, wing, 4, 3);
    addWingLike(TAIL, side, stabilizer, 9, 7);
    addEngine(side < 0 ? LEFT_ENGINE : RIGHT_ENGINE, side);
  }
  // The fin is a wing standing up: build it flat, then swap x and z.
  const start = [skin.length, outline.length, frames.length];
  addWingLike(TAIL, 1, [[0.62, 4.7, 0, 2.75, 0.1, 0], [3.45, 7.05, 0, 1.1, 0.09, 0]], 9, 7);
  [skin, outline, frames].forEach((list, k) => {
    for (let i = start[k]; i < list.length; i += 7) {
      for (const j of [i, i + 3]) [list[j], list[j + 2]] = [list[j + 2], list[j]];
    }
  });
}
buildAirframe();
