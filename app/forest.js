// Extra Trees in the browser. Features match src/vision.py, including the 32-bit rounding.
// Images are 160 x 400 pixels, stored row by row. Filters reflect at the borders like scipy.

const PIXELS = 160 * 400;

/** Running mean along one direction. stride 1 is horizontal, stride 160 is vertical. */
function smooth(values, width, stride, size) {
  const out = new Float32Array(PIXELS);
  const radius = width >> 1;
  for (let i = 0; i < PIXELS; i++) {
    const position = Math.floor(i / stride) % size;
    let total = 0;
    for (let offset = -radius; offset <= radius; offset++) {
      let p = position + offset;
      if (p < 0) p = -p - 1;
      if (p >= size) p = 2 * size - 1 - p;
      total += values[i + (p - position) * stride];
    }
    out[i] = total / width;
  }
  return out;
}

const vertical = (values, width) => smooth(values, width, 160, 400);
const horizontal = (values, width) => smooth(values, width, 1, 160);
const box = (values, width) => horizontal(vertical(values, width), width);

/** The 22 features of every pixel, in the order the trees were trained with. */
function pixelFeatures(gray) {
  const image = Float32Array.from(gray);
  const square = image.map((v) => v * v);
  const features = [image];
  let dark;
  for (const width of [3, 9, 25]) {
    const mean = box(image, width);
    const spread = box(square, width).map((v, i) =>
      Math.sqrt(Math.max(0, v - Math.fround(mean[i] * mean[i]))),
    );
    const contrast = mean.map((v, i) => v - image[i]);
    features.push(
      contrast,
      spread,
      contrast.map((v, i) => v / Math.fround(spread[i] + 2)),
      vertical(image, width).map((v, i) => v - image[i]),
      horizontal(image, width).map((v, i) => v - image[i]),
    );
    if (width === 9) dark = contrast.map((v) => Math.max(0, v));
  }
  for (const width of [5, 17]) {
    features.push(box(dark, width), vertical(dark, width), horizontal(dark, width));
  }
  return features;
}

/** Defect score of every pixel, 0 to 255, averaged over the trees. */
function classify(gray) {
  const features = pixelFeatures(gray);
  const scores = new Uint8ClampedArray(PIXELS);
  for (let i = 0; i < PIXELS; i++) {
    let sum = 0;
    for (const [feature, threshold, left, right, value] of trees) {
      let node = 0;
      while (left[node] >= 0) {
        node = features[feature[node]][i] <= threshold[node] ? left[node] : right[node];
      }
      sum += value[node];
    }
    scores[i] = (sum / trees.length) * 255;
  }
  return scores;
}

/** Pixels in the largest connected region of a mask, diagonals included. */
function largestRegion(mask) {
  const seen = new Uint8Array(mask.length);
  let best = 0;
  for (let start = 0; start < mask.length; start++) {
    if (!mask[start] || seen[start]) continue;
    const region = [start];
    seen[start] = 1;
    for (let k = 0; k < region.length; k++) {
      const pixel = region[k];
      for (const down of [-160, 0, 160]) {
        for (const across of [-1, 0, 1]) {
          const next = pixel + down + across;
          const wraps = Math.abs((pixel % 160) - (next % 160)) > 1;
          if (wraps || !mask[next] || seen[next]) continue;
          region.push(next);
          seen[next] = 1;
        }
      }
    }
    best = Math.max(best, region.length);
  }
  return best;
}
