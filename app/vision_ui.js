// Surface AI: photographs, saved or live predictions, and the human annotation.

const treeModel = vision.report[vision.winner];
const treeCut = treeModel[1];
const PNG = "data:image/png;base64,";
const MINT = [54, 255, 207];
const PINK = [255, 97, 146];

// Examples behind the buttons. The false alarms are each model's largest on a clean view.
const CLEAR = "kos40/Part5.jpg";
const MOSTLY_MISSED = "kos50/Part4.jpg";
const FALSE_ALARM = { trees: "kos45/Part0.jpg", net: "kos10/Part6.jpg" };

let gray; // the photograph
let truth; // its annotation, or null for an uploaded image
let scores; // the model's score per pixel, 0 to 255
let filename;
let request = 0; // counts image requests, so a slow old one cannot replace a newer one

const usesNet = () => $("method").selectedIndex === 1;
const usualCut = () => (usesNet() ? bench.cut : treeCut);
const runModel = () => (usesNet() ? runNet(gray) : classify(gray));

/** Draw the photograph, with the marked pixels in one color. */
function paintPhoto(id, mask, color) {
  const g = ctx(id);
  const image = g.createImageData(160, 400);
  gray.forEach((value, i) => {
    image.data.set(mask?.[i] ? [...color, 255] : [value, value, value, 255], 4 * i);
  });
  g.putImageData(image, 0, 0);
}

/** Pixel overlap of a mask with the annotation. */
function compareMasks(mask) {
  let correct = 0;
  let extra = 0;
  let missed = 0;
  mask.forEach((marked, i) => {
    if (marked && truth[i]) correct++;
    else if (marked) extra++;
    else if (truth[i]) missed++;
  });
  return [correct, extra, missed];
}

function drawPrediction() {
  if (!scores) return;
  const cut = +$("cut").value;
  const mask = scores.map((score) => +(score >= cut));
  const area = largestRegion(mask);
  $("point").textContent = `${cut}/255`;
  paintPhoto("seg", mask, MINT);

  if (usesNet()) {
    $("alarm").textContent = "U-Net";
    $("region").textContent = `Largest region: ${area} pixels. No review rule applied.`;
  } else {
    $("alarm").textContent = area >= triage.cutoff ? "Review flagged" : "Below cutoff";
    $("region").textContent =
      `Largest connected region: ${area} pixels. Review cutoff: ${triage.cutoff}.`;
  }

  if (!truth) {
    $("overlap").textContent = "Unknown";
    $("counts").textContent = "No reference supplied.";
    return;
  }
  const [correct, extra, missed] = compareMasks(mask);
  const total = correct + extra + missed;
  $("overlap").textContent = total ? percent(correct / total) : "Both empty";
  $("counts").textContent = `${correct} correct · ${extra} extra · ${missed} missed pixels`;
}

function drawPhoto(source) {
  $("src").textContent = filename;
  $("engine").textContent = source;
  paintPhoto("raw");
  paintPhoto("refMask", truth, PINK);
  $("refMask").hidden = !truth;
  $("bars").replaceChildren();
  $("whyPixel").textContent = usesNet()
    ? "Switch the model to Extra Trees to trace one pixel through all 24 trees."
    : "Click a pixel on the photograph or prediction to trace its score.";
  $("explain").disabled = usesNet();
  $("cut").value = usualCut();
  drawPrediction();
}

/** Gray values of an image, resized to 160 x 400. */
async function decodePhoto(url) {
  const image = new Image();
  image.src = url;
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = 160;
  canvas.height = 400;
  const g = canvas.getContext("2d");
  g.fillStyle = "#fff"; // behind a see-through picture
  g.fillRect(0, 0, 160, 400);
  g.drawImage(image, 0, 0, 160, 400);
  const rgba = g.getImageData(0, 0, 160, 400).data;
  return Uint8Array.from({ length: PIXELS }, (_, i) =>
    Math.round(0.299 * rgba[4 * i] + 0.587 * rgba[4 * i + 1] + 0.114 * rgba[4 * i + 2]),
  );
}

/** Show a test photograph with the prediction that Python saved. */
async function choosePhoto(name) {
  const ticket = ++request;
  $("photo").value = name;
  $("notice").textContent = "";
  $("upload").value = "";
  const [, photo, annotation, treeScores] = vision.gallery.find((view) => view[0] === name);
  const saved = usesNet() ? neural[name] : treeScores;
  const pictures = [photo, annotation, saved].map((picture) => decodePhoto(PNG + picture));
  const decoded = await Promise.all(pictures);
  if (ticket !== request) return;
  [gray, truth, scores] = decoded;
  filename = name;
  drawPhoto("Prediction saved from Python");
}

/** Run the chosen model on an image from this device. Nothing is uploaded. */
async function openLocalImage(event) {
  const file = event.target.files[0];
  if (!file) return;
  const ticket = ++request;
  const url = URL.createObjectURL(file);
  try {
    const decoded = await decodePhoto(url);
    if (ticket !== request) return;
    gray = decoded;
    truth = null;
    filename = file.name;
    $("photo").selectedIndex = -1;
    scores = runModel();
    drawPhoto("Local inference");
    $("notice").textContent = "Processed locally · unvalidated input";
  } catch {
    if (ticket === request) $("notice").textContent = "Could not process image. Try a JPEG or PNG.";
  } finally {
    URL.revokeObjectURL(url);
  }
}

function runLocally() {
  if (!gray) return;
  scores = runModel();
  drawPhoto(usesNet() ? "Local inference · U-Net" : "Local inference · 24 trees");
}

function saveMask() {
  if (!scores) return;
  const cut = +$("cut").value;
  const canvas = document.createElement("canvas");
  canvas.width = 160;
  canvas.height = 400;
  const g = canvas.getContext("2d");
  const image = g.createImageData(160, 400);
  scores.forEach((score, i) => {
    const value = score >= cut ? 255 : 0;
    image.data.set([value, value, value, 255], 4 * i);
  });
  g.putImageData(image, 0, 0);
  download(`ARGUS-mask-${cut}.png`, canvas.toDataURL());
}

$("photo").onchange = () => choosePhoto($("photo").value);
$("method").onchange = () => {
  if ($("photo").value) choosePhoto($("photo").value);
  else runLocally();
};
$("good").onclick = () => choosePhoto(CLEAR);
$("miss").onclick = () => choosePhoto(MOSTLY_MISSED);
$("falseCase").onclick = () => choosePhoto(usesNet() ? FALSE_ALARM.net : FALSE_ALARM.trees);
$("rerun").onclick = runLocally;
$("upload").onchange = openLocalImage;
$("maskSave").onclick = saveMask;
$("cut").oninput = drawPrediction;
$("restore").onclick = () => {
  $("cut").value = usualCut();
  drawPrediction();
};

$("method").selectedIndex = 1; // open on the stronger model
opened.visionTab = () => {
  if ($("photo").options.length) return;
  for (const [name] of vision.gallery) $("photo").add(new Option(name, name));
  choosePhoto(CLEAR);
};
