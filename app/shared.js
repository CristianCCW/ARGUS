// Helpers used by every tab. The results (data, bench, scans, dents and others) are constants
// that src/assemble.py writes above this file.

const $ = (id) => document.getElementById(id);
const ctx = (id) => $(id).getContext("2d");

/** Define a global that is unpacked from the page the first time a script uses it. */
function lazy(name) {
  Object.defineProperty(globalThis, name, {
    configurable: true,
    get() {
      const value = JSON.parse($("store-" + name).textContent);
      Object.defineProperty(globalThis, name, { value });
      return value;
    },
  });
}
for (const name of ["gallery", "trees", "neural", "kernels"]) lazy(name);

// Results of the surface models, with the photographs only when needed.
const vision = {
  ...visionResults,
  get gallery() {
    return gallery;
  },
};

const percent = (value) => (100 * value).toFixed(1) + "%";
const average = (values) => values.reduce((sum, value) => sum + value, 0) / values.length;
const logistic = (value) => 1 / (1 + Math.exp(-value));

/** A number with its sign, using a real minus sign. */
function signed(value, digits = 3) {
  const sign = value > 0 ? "+" : value < 0 ? "−" : "";
  return sign + Math.abs(value).toFixed(digits);
}

/** Add a table row. Cells may hold HTML, so pass only text from this project. */
function addRow(body, cells) {
  const html = cells.map((cell) => `<td>${cell}</td>`).join("");
  $(body).insertAdjacentHTML("beforeend", `<tr>${html}</tr>`);
}

function download(name, url) {
  const link = document.createElement("a");
  link.download = name;
  link.href = url;
  link.click();
}

// The one comparison of the travel-aware search that had a locked pass rule.
const lockedTravel = travelTest.cases[0];

// Every scan map is a 16 x 16 grid, stored row by row.
const cells = Array.from({ length: 256 }, (_, i) => i);
const column = (cell) => cell % 16;
const row = (cell) => cell >> 4;
const distance2 = (a, b) => (column(a) - column(b)) ** 2 + (row(a) - row(b)) ** 2;

/** Color of a damage score between 0 and 1. */
const scoreColor = (v) => `rgb(${20 + 65 * v},${46 + 201 * v},${67 + 141 * v})`;
