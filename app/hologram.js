// Draws the airframe hologram with WebGL, and with plain canvas lines where WebGL is missing.
// The camera can dive from the whole aircraft down to one real ultrasound scan.

const EYE = 3.4; // distance of the viewer, in half screen heights
const PATCH = 0.12; // half width of the scan shown at the end of the dive, in airframe units
const DIVE = [1, 7, 27, 38].map(Math.log); // magnification at the four stops
const LAYUP = [0, 45, -45, 90, 90, -45, 45, 0]; // an example layup, not the coupon's

const holo = {
  yaw: 2.5,
  pitch: 0.36,
  depth: 0, // 0 whole aircraft, 1 real scan
  pan: [0, 0],
  chosen: LEFT_WING,
  hover: -1,
  wire: false,
  cut: false,
  split: 0, // 0 to 1, moves the regions apart
  alone: false,
  form: 0, // 1 while the points are still flying in
  centre: [0, 0], // where the aircraft sits on screen, -1 to 1
  readings: 24,
  time: 0,
  frames: 0,
  flat: false,
};

let stageCanvas = $("plane");
const smoothstep = (from, to, value) => {
  const t = Math.max(0, Math.min(1, (value - from) / (to - from)));
  return t * t * (3 - 2 * t);
};

/** Everything the camera needs for one frame. */
function camera() {
  const width = stageCanvas.width || 1;
  const height = stageCanvas.height || 1;
  const aspect = width / height;
  const stop = Math.min(2.9999, holo.depth * 3);
  const k = Math.floor(stop);
  const zoom = Math.exp(DIVE[k] + (DIVE[k + 1] - DIVE[k]) * (stop - k));
  const { at, apart } = ZONES[holo.chosen];
  const follow = smoothstep(0, 0.3, holo.depth);
  const target = at.map((v, i) => (v + holo.split * apart[i]) * follow);
  const pitch = holo.pitch + (0.74 - holo.pitch) * smoothstep(0.42, 0.75, holo.depth);
  const [sy, cy, sp, cp] = [Math.sin(holo.yaw), Math.cos(holo.yaw), Math.sin(pitch), Math.cos(pitch)];
  return {
    aspect,
    target,
    scale: 0.107 * Math.min(1, aspect / (1.35 - 0.6 * smoothstep(0.4, 1, holo.depth))) * zoom,
    rows: [
      [cy, -sy, 0],
      [-sy * sp, -cy * sp, cp],
      [sy * cp, cy * cp, sp],
    ],
    // How much of each layer is visible at this depth.
    hull: 1 - 0.94 * smoothstep(0.4, 0.62, holo.depth),
    floor: 1 - smoothstep(0.1, 0.32, holo.depth),
    plies: smoothstep(0.42, 0.6, holo.depth) * (1 - smoothstep(0.76, 0.95, holo.depth)),
    scan: smoothstep(0.76, 0.97, holo.depth),
  };
}

/** Canvas position of a point, as [x, y, distance towards the viewer], or null behind the viewer. */
function projectPoint(point, zone, view = camera()) {
  const p = point.map((v, i) => v + holo.split * ZONES[zone].apart[i] - view.target[i]);
  const [x, y, z] = view.rows.map((r) => view.scale * (r[0] * p[0] + r[1] * p[1] + r[2] * p[2]));
  const w = 1 - z / EYE;
  if (w < 0.05) return null;
  const right = (x + holo.pan[0]) / (view.aspect * w) + holo.centre[0];
  const up = (y + holo.pan[1]) / w + holo.centre[1];
  return [((1 + right) * stageCanvas.width) / 2, ((1 - up) * stageCanvas.height) / 2, z];
}

/**
 * Region under a canvas position, or -1. Tests every triangle and keeps the nearest.
 * It runs on every mouse move, so the loop makes no arrays.
 */
function zoneAt(px, py) {
  const { rows, scale, target, aspect } = camera();
  const [[ax, ay, az], [bx, by, bz], [cx, cy, cz]] = rows.map((r) => r.map((v) => v * scale));
  // The pointer as a line of sight: a point lies on it when x + pan is this share of its w.
  const right = ((2 * px) / stageCanvas.width - 1 - holo.centre[0]) * aspect;
  const up = 1 - (2 * py) / stageCanvas.height - holo.centre[1];
  const shift = ZONES.map(({ apart }) => apart.map((v, i) => holo.split * v - target[i]));
  const [u, v, depth] = [new Float64Array(3), new Float64Array(3), new Float64Array(3)];
  let best = -Infinity;
  let found = -1;
  triangles: for (let i = 0; i < skin.length; i += 21) {
    const zone = skin[i + 6];
    if (holo.alone && zone !== holo.chosen) continue;
    const move = shift[zone];
    for (let k = 0; k < 3; k++) {
      const x = skin[i + 7 * k] + move[0];
      const y = skin[i + 7 * k + 1] + move[1];
      const z = skin[i + 7 * k + 2] + move[2];
      depth[k] = cx * x + cy * y + cz * z;
      const w = 1 - depth[k] / EYE;
      if (w < 0.05) continue triangles; // behind the viewer
      u[k] = ax * x + ay * y + az * z + holo.pan[0] - right * w;
      v[k] = bx * x + by * y + bz * z + holo.pan[1] - up * w;
    }
    const near = Math.max(depth[0], depth[1], depth[2]);
    if (near <= best) continue;
    const first = u[0] * v[1] - u[1] * v[0];
    const second = u[1] * v[2] - u[2] * v[1];
    const third = u[2] * v[0] - u[0] * v[2];
    if (Math.min(first, second, third) < 0 && Math.max(first, second, third) > 0) continue;
    best = near;
    found = zone;
  }
  return found;
}

// ---- Layers built in JavaScript: position (3), color (3), cover (1). Cover 0 adds light only. ----

const glowLine = (list, a, b, color, cover = 0) => list.push(...a, ...color, cover, ...b, ...color, cover);
const glowQuad = (list, a, b, c, d, color, cover) => {
  for (const point of [a, b, c, a, c, d]) list.push(...point, ...color, cover);
};
const shade = (color, light) => color.map((v) => v * light);

/** Turning rings under the aircraft. */
function floorRings(light) {
  const list = [];
  const centre = [0, 0.2, -2.7];
  const point = (radius, angle) => [
    centre[0] + radius * Math.cos(angle),
    centre[1] + radius * Math.sin(angle),
    centre[2],
  ];
  const arc = (radius, from, to, color) => {
    const steps = Math.ceil((to - from) * 24);
    for (let i = 0; i < steps; i++) {
      const [a, b] = [i, i + 1].map((k) => from + ((to - from) * k) / steps);
      glowLine(list, point(radius, a), point(radius, b), color);
    }
  };
  const ice = shade([0.3, 0.72, 0.95], light);
  const turn = holo.time * 0.06;
  const full = 2 * Math.PI;
  arc(9.2, 0, full, shade(ice, 0.34));
  arc(6.3, 0, full, shade(ice, 0.2));
  arc(3.1, 0, full, shade(ice, 0.16));
  for (let k = 0; k < 3; k++) arc(9.6, turn + (k * full) / 3, turn + (k * full) / 3 + 1.1, shade(ice, 0.75));
  for (let k = 0; k < 2; k++) {
    arc(8.2, -1.7 * turn + k * Math.PI, -1.7 * turn + k * Math.PI + 0.7, shade([1, 0.7, 0.32], 0.55 * light));
  }
  for (let k = 0; k < 120; k++) {
    const angle = (k * full) / 120 + turn;
    const long = k % 10 === 0;
    glowLine(list, point(9.2, angle), point(long ? 8.75 : 9, angle), shade(ice, long ? 0.7 : 0.3));
  }
  return list;
}

/** Eight thin sheets with fiber lines, for the third stop. */
function plySheets(light) {
  const list = [];
  const gap = 0.2 * light;
  LAYUP.forEach((degrees, k) => {
    const height = (LAYUP.length - 1) / 2 - k;
    const place = patchPoint(0.55 + height * gap * 1.25);
    const color = shade(k === 3 || k === 4 ? [1, 0.7, 0.32] : [0.36, 0.82, 1], light * 0.5);
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, y]) => place(x, y));
    corners.forEach((c, i) => glowLine(list, c, corners[(i + 1) % 4], shade(color, 1.8)));
    const angle = (degrees * Math.PI) / 180;
    const [dx, dy] = [Math.cos(angle), Math.sin(angle)];
    for (let offset = -1.35; offset <= 1.36; offset += 0.135) {
      const ends = clipToSquare(-dy * offset, dx * offset, dx, dy);
      if (ends) glowLine(list, place(...ends[0]), place(...ends[1]), shade(color, 0.75));
    }
  });
  return list;
}

/** Where a line through (x, y) enters and leaves the square from -1 to 1. */
function clipToSquare(x, y, dx, dy) {
  let [from, to] = [-9, 9];
  for (const [start, step] of [[x, dx], [y, dy]]) {
    if (Math.abs(step) < 1e-9) {
      if (Math.abs(start) > 1) return null;
      continue;
    }
    const [a, b] = [(-1 - start) / step, (1 - start) / step].sort((p, q) => p - q);
    [from, to] = [Math.max(from, a), Math.min(to, b)];
  }
  return from < to ? [[x + from * dx, y + from * dy], [x + to * dx, y + to * dy]] : null;
}

/** Turns patch coordinates (-1 to 1) into airframe coordinates at the chosen region. */
function patchPoint(height) {
  const { at, apart } = ZONES[holo.chosen];
  const [x0, y0, z0] = at.map((v, i) => v + holo.split * apart[i]);
  return (x, y, z = height) => [x0 + x * PATCH, y0 + y * PATCH, z0 + z * PATCH];
}

/** The measured coupon as blocks: height is the echo loss of the complete scan. */
function scanBlocks(light) {
  const list = [];
  const demo = scans.demos[typicalCoupon];
  const path = probePath("Boundary", typicalCoupon, 24).slice(0, holo.readings);
  const mean = predictMap(demo.e, path);
  const place = patchPoint(0);
  const half = 0.0575;
  const box = (x, y, low, high, wide, color, cover) => {
    const [l, r, t, b] = [x - wide, x + wide, y - wide, y + wide];
    const ring = [[l, t], [r, t], [r, b], [l, b]];
    glowQuad(list, ...ring.map(([u, v]) => place(u, v, high)), color, cover);
    ring.forEach(([u, v], i) => {
      const [u2, v2] = ring[(i + 1) % 4];
      const dim = shade(color, i % 2 ? 0.42 : 0.6);
      glowQuad(list, place(u, v, low), place(u2, v2, low), place(u2, v2, high), place(u, v, high), dim, cover);
    });
  };
  const spot = (cell) => [(column(cell) - 7.5) / 8, (row(cell) - 7.5) / 8];
  const top = (cell) => 0.05 + 0.62 * light * demo.e[cell];
  for (const cell of cells) {
    const mapped = path.length > 0 && mean[cell] >= scans.mapper.cut;
    const color = mapped ? [0.2, 0.78, 0.64] : [0.09, 0.2, 0.3].map((v) => v * (0.75 + 0.9 * demo.e[cell]));
    box(...spot(cell), 0, top(cell), half, shade(color, light), 0.96 * light);
  }
  path.forEach((cell, i) => {
    const latest = i === path.length - 1;
    const color = latest ? [1, 0.74, 0.36] : demo.e[cell] > 0.5 ? [1, 1, 1] : [0.45, 0.7, 0.85];
    box(...spot(cell), top(cell), latest ? 1.3 : 0.98, latest ? 0.02 : 0.013, shade(color, light), 0.9 * light);
  });
  // Edge of the damage in the separate reference scan.
  const damaged = (r, c) => r >= 0 && c >= 0 && r < 16 && c < 16 && demo.y[16 * r + c] === "1";
  const pink = shade([1, 0.42, 0.6], light);
  const edge = (x1, y1, x2, y2) => {
    const w = 0.014;
    const flat = x1 === x2 ? [[x1 - w, y1], [x1 + w, y1], [x2 + w, y2], [x2 - w, y2]]
      : [[x1, y1 - w], [x2, y1 - w], [x2, y2 + w], [x1, y1 + w]];
    glowQuad(list, ...flat.map(([x, y]) => place(x, y, 0.76)), pink, light);
  };
  for (let r = 0; r <= 16; r++) {
    for (let c = 0; c <= 16; c++) {
      const [x, y] = [c / 8 - 1, r / 8 - 1];
      if (damaged(r, c) !== damaged(r, c - 1)) edge(x, y, x, y + 0.125);
      if (damaged(r, c) !== damaged(r - 1, c)) edge(x, y, x + 0.125, y);
    }
  }
  return list;
}

// ---- WebGL ----

const CAMERA_CODE = `
  uniform mat3 turn; uniform vec3 target; uniform vec2 centre, pan; uniform float scale, aspect;
  vec4 onScreen(vec3 q) {
    float w = 1. - q.z / ${EYE.toFixed(2)};
    return vec4((q.x + pan.x) / aspect + centre.x * w, q.y + pan.y + centre.y * w, -q.z * .27, w);
  }`;
const HULL_VERTEX = `
  attribute vec3 position, normal; attribute float zone;
  uniform vec3 apart[6]; uniform float split, form, pixel; uniform mediump float time, kind;
  varying float vFacing, vZone, vLong, vHigh;
  ${CAMERA_CODE}
  void main() {
    vec3 p = position, n = normal; float z = zone;
    if (kind > 1.5) { p += normal * form; n = vec3(0., 0., 1.); }
    if (z > 5.5) {
      z -= 2.;
      vec2 hub = vec2(z < 4.5 ? -2.9 : 2.9, -.98);
      float a = time * 1.6;
      p.xz = hub + mat2(cos(a), sin(a), -sin(a), cos(a)) * (p.xz - hub);
    }
    vLong = p.y; vHigh = p.z; vZone = z;
    vec3 q = turn * (p + split * apart[int(z + .5)] - target) * scale;
    vFacing = dot(normalize(turn * n), normalize(vec3(0., 0., ${EYE.toFixed(2)}) - q));
    gl_Position = onScreen(q);
    gl_PointSize = pixel;
  }`;
const HULL_FRAGMENT = `
  precision mediump float;
  varying float vFacing, vZone, vLong, vHigh;
  uniform float chosen, hover, alone, strength, sweep; uniform mediump float time, kind;
  void main() {
    float mine = step(abs(vZone - chosen), .4), hot = step(abs(vZone - hover), .4);
    float rim = pow(1. - abs(vFacing), 2.2);
    float wave = exp(-pow((vLong - sweep) * 2.6, 2.));
    vec3 color = mix(vec3(.30, .76, 1.), vec3(1., .68, .30), max(mine, hot * .7));
    float light;
    if (kind < .5) light = (.055 + .1 * mine + .8 * rim) * (.86 + .14 * sin(vHigh * 70. - time * 3.)) + .22 * wave;
    else if (kind < 1.5) light = .34 + .16 * mine + .3 * rim + .7 * wave;
    else light = .8;
    light *= strength * mix(1., .1, alone * (1. - mine));
    gl_FragColor = vec4(color * light, 0.);
  }`;
const GLOW_VERTEX = `
  attribute vec3 position, color; attribute float cover;
  varying vec4 vColor;
  ${CAMERA_CODE}
  void main() {
    vColor = vec4(color, cover);
    gl_Position = onScreen(turn * (position - target) * scale);
  }`;
const GLOW_FRAGMENT = `precision mediump float; varying vec4 vColor; void main() { gl_FragColor = vColor; }`;
const FULL_VERTEX = `
  attribute vec2 position; varying vec2 at;
  void main() { at = position * .5 + .5; gl_Position = vec4(position, 0., 1.); }`;
const BACK_FRAGMENT = `
  precision mediump float; varying vec2 at; uniform vec2 size, centre; uniform float warm;
  void main() {
    vec2 p = (at * 2. - 1. - centre) * vec2(size.x / size.y, 1.);
    float glow = exp(-dot(p, p) * .75);
    vec3 cold = mix(vec3(.013, .024, .043), vec3(.022, .088, .135), glow);
    vec3 gold = mix(vec3(.026, .021, .022), vec3(.150, .098, .045), glow);
    gl_FragColor = vec4(mix(cold, gold, warm * .85), 1.);
  }`;
const BLUR_FRAGMENT = `
  precision mediump float; varying vec2 at; uniform sampler2D image; uniform vec2 step1; uniform float gain;
  void main() {
    vec3 sum = texture2D(image, at).rgb * .227;
    for (int i = 1; i < 5; i++) {
      float d = float(i) * 1.4;
      float w = i == 1 ? .194 : i == 2 ? .121 : i == 3 ? .054 : .016;
      sum += (texture2D(image, at + step1 * d).rgb + texture2D(image, at - step1 * d).rgb) * w;
    }
    gl_FragColor = vec4(sum * gain, 0.);
  }`;

let gl = null;
let gpu = null; // programs, buffers and textures

function compile(vertex, fragment) {
  const program = gl.createProgram();
  for (const [kind, code] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(kind);
    gl.shaderSource(shader, code);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  const at = {};
  const count = gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < count; i++) {
    const name = gl.getActiveUniform(program, i).name.replace("[0]", "");
    at[name] = gl.getUniformLocation(program, name);
  }
  return { program, at };
}

function makeBuffer(values) {
  const buffer = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
  if (values) gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(values), gl.STATIC_DRAW);
  return { buffer, count: values ? values.length / 7 : 0 };
}

/** Points on the skin, each with the direction it flies in from. */
function dust(count) {
  const list = [];
  for (let k = 0; k < count; k++) {
    const i = 7 * Math.floor(((k + 0.5) / count) * (skin.length / 7));
    const angle = k * 2.399963;
    const lift = 1 - (2 * ((k * 0.618034) % 1));
    const out = Math.sqrt(1 - lift * lift);
    const reach = 5 + 9 * ((k * 0.754877) % 1);
    list.push(...skin.slice(i, i + 3));
    list.push(reach * out * Math.cos(angle), reach * out * Math.sin(angle), reach * lift, skin[i + 6]);
  }
  return list;
}

function setupGpu() {
  const options = { alpha: false, antialias: true, depth: true, powerPreference: "high-performance" };
  gl = stageCanvas.getContext("webgl", options);
  if (!gl) return false;
  gpu = {
    hull: compile(HULL_VERTEX, HULL_FRAGMENT),
    glow: compile(GLOW_VERTEX, GLOW_FRAGMENT),
    back: compile(FULL_VERTEX, BACK_FRAGMENT),
    blur: compile(FULL_VERTEX, BLUR_FRAGMENT),
    skin: makeBuffer(skin),
    outline: makeBuffer(outline),
    frames: makeBuffer(frames),
    dust: makeBuffer(dust(5200)),
    rings: makeBuffer(),
    plies: makeBuffer(),
    blocks: makeBuffer(),
    full: gl.createBuffer(),
    blocksKey: "",
    glowSize: "",
    screens: [],
  };
  gl.bindBuffer(gl.ARRAY_BUFFER, gpu.full);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  return true;
}

function fill(target, values) {
  gl.bindBuffer(gl.ARRAY_BUFFER, target.buffer);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(values), gl.DYNAMIC_DRAW);
  target.count = values.length / 7;
}

function attributes(program, sizes) {
  const total = 4 * Object.values(sizes).reduce((a, b) => a + b, 0);
  let offset = 0;
  for (const [name, size] of Object.entries(sizes)) {
    const place = gl.getAttribLocation(program, name);
    if (place >= 0) {
      gl.enableVertexAttribArray(place);
      gl.vertexAttribPointer(place, size, gl.FLOAT, false, total, offset);
    }
    offset += 4 * size;
  }
}

function useCamera({ program, at }, view) {
  gl.useProgram(program);
  const [a, b, c] = view.rows;
  gl.uniformMatrix3fv(at.turn, false, [a[0], b[0], c[0], a[1], b[1], c[1], a[2], b[2], c[2]]);
  gl.uniform3fv(at.target, view.target);
  gl.uniform2fv(at.centre, holo.centre);
  gl.uniform2fv(at.pan, holo.pan);
  gl.uniform1f(at.scale, view.scale);
  gl.uniform1f(at.aspect, view.aspect);
}

function drawHull(source, kind, strength) {
  const { program, at } = gpu.hull;
  gl.bindBuffer(gl.ARRAY_BUFFER, source.buffer);
  attributes(program, { position: 3, normal: 3, zone: 1 });
  gl.uniform1f(at.kind, kind);
  gl.uniform1f(at.strength, strength);
  gl.drawArrays([gl.TRIANGLES, gl.LINES, gl.POINTS][kind], 0, source.count);
}

function drawGlow(source, mode, view) {
  if (!source.count) return;
  useCamera(gpu.glow, view);
  gl.bindBuffer(gl.ARRAY_BUFFER, source.buffer);
  attributes(gpu.glow.program, { position: 3, color: 3, cover: 1 });
  gl.drawArrays(mode, 0, source.count);
}

function startHull(view) {
  const { at } = gpu.hull;
  useCamera(gpu.hull, view);
  gl.uniform3fv(at.apart, ZONES.flatMap((zone) => zone.apart));
  gl.uniform1f(at.split, holo.split);
  gl.uniform1f(at.time, holo.time);
  gl.uniform1f(at.form, holo.form ** 2);
  gl.uniform1f(at.pixel, Math.max(1.5, stageCanvas.height / 560));
  gl.uniform1f(at.chosen, holo.chosen);
  gl.uniform1f(at.hover, holo.hover);
  gl.uniform1f(at.alone, holo.alone ? 1 : 0);
  gl.uniform1f(at.sweep, ((holo.time * 2.6) % 26) - 13);
}

/** Aircraft, rings, plies and scan. The soft pass is the small copy that becomes the glow. */
function drawScene(view, soft) {
  const solid = view.hull * (1 - holo.form);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  gl.disable(gl.DEPTH_TEST);
  if (view.floor > 0.01) drawGlow(gpu.rings, gl.LINES, view);
  if (solid > 0.01) {
    startHull(view);
    if (soft) {
      drawHull(gpu.outline, 1, solid * 0.35);
      if (holo.cut) drawHull(gpu.frames, 1, solid * 0.3);
    } else {
      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      if (!holo.wire && !holo.cut) {
        gl.enable(gl.POLYGON_OFFSET_FILL);
        gl.polygonOffset(1.5, 3);
        gl.colorMask(false, false, false, false);
        drawHull(gpu.skin, 0, 1);
        gl.colorMask(true, true, true, true);
        drawHull(gpu.skin, 0, solid);
        gl.disable(gl.POLYGON_OFFSET_FILL);
        gl.depthMask(false);
        drawHull(gpu.outline, 1, solid);
        gl.depthFunc(gl.GREATER);
        drawHull(gpu.outline, 1, solid * 0.13);
        gl.depthMask(true);
      } else {
        gl.disable(gl.DEPTH_TEST);
        if (!holo.wire) drawHull(gpu.skin, 0, solid * 0.4);
        drawHull(gpu.outline, 1, solid * (holo.cut ? 0.3 : 0.75));
        if (holo.cut) drawHull(gpu.frames, 1, solid * 0.9);
      }
      gl.disable(gl.DEPTH_TEST);
    }
  }
  if (view.hull > 0.5 && holo.form > 0.002) {
    startHull(view);
    drawHull(gpu.dust, 2, 0.8 * (1 - 0.5 * holo.form) * Math.min(1, 4 * holo.form));
  }
  if (view.plies > 0.01) drawGlow(gpu.plies, gl.LINES, view);
  if (view.scan > 0.01) {
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.depthFunc(gl.LEQUAL);
    drawGlow(gpu.blocks, gl.TRIANGLES, view);
    gl.disable(gl.DEPTH_TEST);
  }
}

/** Two small textures, a quarter of the canvas in each direction. */
function glowScreens() {
  const size = [stageCanvas.width >> 2, stageCanvas.height >> 2].map((v) => Math.max(1, v));
  if (gpu.glowSize === size.join()) return size;
  for (const { texture, frame, depth } of gpu.screens) {
    gl.deleteTexture(texture);
    gl.deleteFramebuffer(frame);
    gl.deleteRenderbuffer(depth);
  }
  gpu.screens = [0, 1].map(() => {
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, ...size, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) {
      gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    const depth = gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, depth);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, ...size);
    const frame = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
    return { texture, frame, depth };
  });
  gpu.glowSize = size.join();
  return size;
}

function drawFull({ program, at }, set) {
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gpu.full);
  attributes(program, { position: 2 });
  set(at);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}

function drawGpu(view, bloom) {
  if (view.floor > 0.01) fill(gpu.rings, floorRings(view.floor * (1 - 0.7 * holo.form)));
  if (view.plies > 0.01) fill(gpu.plies, plySheets(view.plies));
  const key = [view.scan.toFixed(2), holo.readings, holo.chosen, holo.split].join();
  if (view.scan > 0.01 && gpu.blocksKey !== key) {
    fill(gpu.blocks, scanBlocks(view.scan));
    gpu.blocksKey = key;
  }
  const screen = [stageCanvas.width, stageCanvas.height];
  if (bloom) {
    const size = glowScreens();
    const [first, second] = gpu.screens;
    gl.viewport(0, 0, ...size);
    gl.bindFramebuffer(gl.FRAMEBUFFER, first.frame);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    drawScene(view, true);
    gl.disable(gl.BLEND);
    gl.bindFramebuffer(gl.FRAMEBUFFER, second.frame);
    gl.bindTexture(gl.TEXTURE_2D, first.texture);
    drawFull(gpu.blur, (at) => {
      gl.uniform2f(at.step1, 1 / size[0], 0);
      gl.uniform1f(at.gain, 1);
    });
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(0, 0, ...screen);
  gl.disable(gl.BLEND);
  gl.disable(gl.DEPTH_TEST);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  drawFull(gpu.back, (at) => {
    gl.uniform2fv(at.size, screen);
    gl.uniform2fv(at.centre, holo.centre);
    gl.uniform1f(at.warm, smoothstep(0.5, 1, holo.depth));
  });
  drawScene(view, false);
  if (bloom) {
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.bindTexture(gl.TEXTURE_2D, gpu.screens[1].texture);
    drawFull(gpu.blur, (at) => {
      gl.uniform2f(at.step1, 0, 4 / screen[1]);
      gl.uniform1f(at.gain, 1.15 - 0.75 * view.scan);
    });
  }
}

/** Without WebGL: the same shapes as plain lines. */
function drawFlat(view) {
  const g = stageCanvas.getContext("2d");
  g.fillStyle = "#050b14";
  g.fillRect(0, 0, stageCanvas.width, stageCanvas.height);
  const stroke = (list, color, wanted) => {
    g.strokeStyle = color;
    g.beginPath();
    for (let i = 0; i < list.length; i += 14) {
      const zone = list[i + 6] > 5 ? list[i + 6] - FAN : list[i + 6];
      if (!wanted(zone)) continue;
      const [a, b] = [0, 7].map((k) => projectPoint(list.slice(i + k, i + k + 3), zone, view));
      if (a && b) {
        g.moveTo(a[0], a[1]);
        g.lineTo(b[0], b[1]);
      }
    }
    g.stroke();
  };
  g.globalAlpha = view.hull;
  if (!holo.alone) stroke(outline, "#2d6c8c", (zone) => zone !== holo.chosen);
  stroke(outline, "#ffb454", (zone) => zone === holo.chosen);
  if (holo.cut) stroke(frames, "#7fd4ff", (zone) => zone === holo.chosen);
  g.globalAlpha = 1;
  if (view.scan > 0.01) {
    const demo = scans.demos[typicalCoupon];
    const path = probePath("Boundary", typicalCoupon, 24).slice(0, holo.readings);
    const mean = predictMap(demo.e, path);
    const size = (0.6 * view.scan * Math.min(stageCanvas.width, stageCanvas.height)) / 16;
    const left = ((1 + holo.centre[0]) * stageCanvas.width) / 2 - 8 * size;
    const above = ((1 - holo.centre[1]) * stageCanvas.height) / 2 - 8 * size;
    for (const cell of cells) {
      g.fillStyle = path.includes(cell) ? "#fff" : mean[cell] >= scans.mapper.cut ? "#2fae9b" : "#173246";
      g.fillRect(left + column(cell) * size, above + row(cell) * size, size - 1, size - 1);
    }
    // Reference damage: a line wherever a damaged cell meets a sound one.
    const damaged = (x, y) => x >= 0 && x < 16 && y >= 0 && y < 16 && demo.y[16 * y + x] === "1";
    g.strokeStyle = "#ff6b99";
    g.lineWidth = 3;
    g.beginPath();
    for (const cell of cells) {
      const [x, y] = [column(cell), row(cell)];
      if (!damaged(x, y)) continue;
      const sides = [[-1, 0, 0, 0, 0, 1], [1, 0, 1, 0, 1, 1], [0, -1, 0, 0, 1, 0], [0, 1, 0, 1, 1, 1]];
      for (const [dx, dy, ax, ay, bx, by] of sides) {
        if (damaged(x + dx, y + dy)) continue;
        g.moveTo(left + (x + ax) * size, above + (y + ay) * size);
        g.lineTo(left + (x + bx) * size, above + (y + by) * size);
      }
    }
    g.stroke();
    g.lineWidth = 1;
  }
}

/** Sharpness levels: pixels per screen pixel, then whether to draw the glow. */
const LEVELS = [[2, true], [1.5, true], [1, true], [1, false]];
let level = 0;

function drawHologram() {
  const { clientWidth, clientHeight } = stageCanvas;
  if (!clientWidth || !clientHeight) return;
  const [cap, bloom] = LEVELS[level];
  const ratio = Math.min(devicePixelRatio || 1, cap);
  const [width, height] = [clientWidth, clientHeight].map((v) => Math.round(v * ratio));
  if (stageCanvas.width !== width || stageCanvas.height !== height) {
    stageCanvas.width = width;
    stageCanvas.height = height;
  }
  const view = camera();
  if (holo.flat) drawFlat(view);
  else if (!gl.isContextLost()) drawGpu(view, bloom);
  holo.frames++;
}

try {
  holo.flat = !setupGpu();
} catch (error) {
  console.warn("The 3D view could not start.", error);
  // A canvas that has given out a WebGL context cannot give a 2D one, so use a fresh one.
  const fresh = stageCanvas.cloneNode(true);
  stageCanvas.replaceWith(fresh);
  stageCanvas = fresh;
  holo.flat = true;
}
stageCanvas.addEventListener("webglcontextlost", (event) => event.preventDefault());
stageCanvas.addEventListener("webglcontextrestored", () => {
  setupGpu();
  drawHologram();
});
