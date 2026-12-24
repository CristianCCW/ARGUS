// Run the U-Net in Node on raw 160 x 400 images and compare with the masks saved by Python.
const fs = require("fs");
const [, , folder, cut] = process.argv;
const source = fs.readFileSync(folder + "/network.js", "utf8");
const { runNet } = new Function(source + ";return {runNet}")();

const PIXELS = 160 * 400;
const bytes = fs.readFileSync(folder + "/images.bin"); // photograph, saved scores, and so on
let changed = 0;
for (let start = 0; start < bytes.length; start += 2 * PIXELS) {
  const saved = bytes.subarray(start + PIXELS, start + 2 * PIXELS);
  const again = runNet(bytes.subarray(start, start + PIXELS));
  for (let i = 0; i < PIXELS; i++) changed += again[i] >= +cut !== saved[i] >= +cut;
}
console.log(changed + "/" + bytes.length / 2);
