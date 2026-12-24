// The small U-Net in plain JavaScript. Weights come from src/kernels.py as `kernels`:
// ten 3 x 3 layers of [weights, biases], then the final 1 x 1 layer.

/** Add one 3 x 3 filter over a padded channel to `out`. Written out in full, because this loop
 *  does nearly all the work. */
function addFiltered(out, padded, width, [a0, a1, a2, b0, b1, b2, c0, c1, c2]) {
  const below = width + 2;
  const below2 = 2 * below;
  for (let j = 0, i = 0; j < out.length; i += 2) {
    for (const end = i + width; i < end; i++, j++) {
      out[j] +=
        padded[i] * a0 +
        padded[i + 1] * a1 +
        padded[i + 2] * a2 +
        padded[i + below] * b0 +
        padded[i + below + 1] * b1 +
        padded[i + below + 2] * b2 +
        padded[i + below2] * c0 +
        padded[i + below2 + 1] * c1 +
        padded[i + below2 + 2] * c2;
    }
  }
}

/** Defect score of every pixel of a 160 x 400 gray image, 0 to 255. */
function runNet(gray) {
  let layer = 0;

  /** 3 x 3 convolution with zero padding, then ReLU. */
  function convolve(channels, width, height) {
    const [weights, biases] = kernels[layer++];
    const stride = width + 2;
    const padded = channels.map((channel) => {
      const out = new Float32Array(stride * (height + 2));
      for (let y = 0; y < height; y++) {
        out.set(channel.subarray(y * width, (y + 1) * width), (y + 1) * stride + 1);
      }
      return out;
    });
    let k = 0;
    return Array.from(biases, (bias) => {
      const out = new Float32Array(width * height).fill(bias);
      for (const channel of padded) {
        addFiltered(out, channel, width, weights.slice(k, k + 9));
        k += 9;
      }
      for (let i = 0; i < out.length; i++) if (out[i] < 0) out[i] = 0;
      return out;
    });
  }

  const block = (channels, width, height) =>
    convolve(convolve(channels, width, height), width, height);

  /** Halve the size, keeping the largest of each 2 x 2 pixels. */
  function pool(channels, width) {
    return channels.map((channel) => {
      const out = new Float32Array(channel.length / 4);
      for (let i = 0; i < out.length; i++) {
        const j = 2 * i + Math.floor(i / (width / 2)) * width;
        out[i] = Math.max(channel[j], channel[j + 1], channel[j + width], channel[j + width + 1]);
      }
      return out;
    });
  }

  /** Double the size by repeating each pixel. */
  function expand(channels, width) {
    return channels.map((channel) => {
      const out = new Float32Array(channel.length * 4);
      for (let i = 0; i < channel.length; i++) {
        const j = 2 * i + Math.floor(i / width) * width * 2;
        out[j] = out[j + 1] = out[j + 2 * width] = out[j + 2 * width + 1] = channel[i];
      }
      return out;
    });
  }

  // Down twice, then back up, joining each level with the features of the same size.
  const full = block([Float32Array.from(gray, (v) => v / 64 - 2)], 160, 400);
  const half = block(pool(full, 160), 80, 200);
  const quarter = block(pool(half, 80), 40, 100);
  const upHalf = block(half.concat(expand(quarter, 40)), 80, 200);
  const upFull = block(full.concat(expand(upHalf, 80)), 160, 400);

  const [weights, biases] = kernels[10];
  const scores = new Uint8ClampedArray(gray.length);
  for (let i = 0; i < scores.length; i++) {
    let sum = biases[0];
    for (let j = 0; j < 8; j++) sum += weights[j] * upFull[j][i];
    scores[i] = 255 / (1 + Math.exp(-sum));
  }
  return scores;
}
