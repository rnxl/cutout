"use strict";

const get = (id) => document.getElementById(id);
const picker = get("file-picker");
const stage = get("stage");
const frame = get("image-frame");
const original = get("original");
const result = get("result");
const matteProof = get("matte-proof");
const processButton = get("process");
const downloads = [get("download"), get("mobile-download")];
const refine = get("refine");
const model = get("model");
const slider = get("comparison");
const zoom = get("zoom");
const status = get("status");
const modeButtons = [...document.querySelectorAll("button[data-mode]")];
const swatches = [...document.querySelectorAll("button[data-bg]")];
const sample = {
  url: "/citrus.jpg", name: "citrus.jpg", type: "image/jpeg",
  width: 1280, height: 856, sample: true, file: null,
};
let current = sample;
let rendered = null;
let active = null;
let selection = 0;
let dragDepth = 0;

function message(text, isError = false) {
  status.textContent = text;
  status.dataset.error = String(isError);
}

function discard(url) {
  if (url && url.startsWith("blob:")) URL.revokeObjectURL(url);
}

function setMode(mode) {
  if (!rendered) mode = "original";
  stage.dataset.mode = mode;
  get("view-state").textContent = {original:"Original",compare:"Comparison",cutout:"Cutout",mask:"Matte"}[mode];
  slider.hidden = mode !== "compare";
  for (const button of modeButtons) {
    button.disabled = !rendered && button.dataset.mode !== "original";
    button.setAttribute("aria-pressed", String(mode === button.dataset.mode));
  }
  for (const button of swatches) button.disabled = mode === "original" || mode === "mask";
}

function updateControls() {
  processButton.disabled = Boolean(active);
  processButton.textContent = active ? "Processing…" : rendered ? "Run again" : "Remove background";
  refine.disabled = Boolean(active);
  model.disabled = Boolean(active);
  get("busy").hidden = !active;
  stage.setAttribute("aria-busy", String(Boolean(active)));
  for (const download of downloads) {
    download.setAttribute("aria-disabled", String(!rendered));
    if (rendered) {
      download.href = rendered;
      download.download = current.name.replace(/\.[^.]+$/, "") + "-cutout.png";
      download.tabIndex = 0;
    } else {
      download.removeAttribute("href");
      download.removeAttribute("download");
      download.tabIndex = -1;
    }
  }
}

function clearResult() {
  const previous = rendered;
  rendered = null;
  result.removeAttribute("src");
  matteProof.removeAttribute("src");
  matteProof.hidden = true;
  result.hidden = true;
  setMode("original");
  updateControls();
  discard(previous);
}

function beginSelection() {
  ++selection;
  active?.abort();
  active = null;
  updateControls();
  return selection;
}

function showSource(source) {
  const previous = current.url;
  current = source;
  get("workspace-title").innerHTML = 'Background out, <em>subject in</em>';
  get("workspace-description").textContent = "Remove a background, inspect the edges, and save a transparent PNG.";
  clearResult();
  original.src = source.url;
  original.alt = source.sample ? "Whole and sliced oranges on a sage green background" : "Original uploaded image";
  frame.style.setProperty("--ratio", source.width / source.height);
  frame.style.setProperty("--natural-width", source.width + "px");
  frame.style.setProperty("--natural-height", source.height + "px");
  setZoom(false);
  frame.classList.toggle("sample-frame", source.sample);
  get("file-name").textContent = source.name;
  get("file-name").title = source.name;
  get("sample-tag").hidden = !source.sample;
  get("restore-sample").hidden = source.sample;
  get("inspection-mark").hidden = true;
  const dimensions = source.width + " × " + source.height;
  get("dimensions").textContent = dimensions;
  get("export-resolution").textContent = dimensions;
  slider.value = 50;
  setSplit();
  if (previous !== source.url) discard(previous);
}

function setZoom(actual) {
  stage.dataset.zoom = actual ? "actual" : "fit";
  zoom.setAttribute("aria-pressed", String(actual));
  if (actual) {
    stage.tabIndex = 0;
    stage.setAttribute("aria-label", "Image preview at original pixel size; scroll to inspect");
    stage.setAttribute("data-lenis-prevent", "");
    centerInspection(true);
  } else {
    stage.removeAttribute("tabindex");
    stage.removeAttribute("aria-label");
    stage.removeAttribute("data-lenis-prevent");
  }
  setHandle();
}

function centerInspection(vertical = false) {
  const x = frame.offsetLeft + current.width * Number(slider.value) / 100;
  stage.scrollLeft = x - stage.clientWidth / 2;
  if (vertical) stage.scrollTop = frame.offsetTop + current.height / 2 - stage.clientHeight / 2;
}

function setHandle() {
  const position = frame.clientWidth * Number(slider.value) / 100;
  const safePosition = Math.max(20, Math.min(frame.clientWidth - 20, position));
  frame.style.setProperty("--handle-offset", (safePosition - position) + "px");
}

function setSplit() {
  frame.style.setProperty("--split", slider.value + "%");
  frame.classList.toggle("hide-original-label", Number(slider.value) < 23);
  frame.classList.toggle("hide-result-label", Number(slider.value) > 77);
  slider.setAttribute("aria-valuetext", slider.value + " percent across the image");
  setHandle();
  if (stage.dataset.zoom === "actual") centerInspection();
}

new ResizeObserver(setHandle).observe(frame);

function describeModel() {
  get("model-note").textContent = model.value === "detail"
    ? "Fine detail uses a 224 MB model plus 4.6 MB of support weights installed on this computer. It needs more memory and processing time."
    : "Fast uses a 4.6 MB model installed on this computer. A quick first pass for many photographs.";
}

function inspectSampleEdge() {
  if (!current.sample || new URLSearchParams(location.search).get("inspect") !== "rind") return;
  get("workspace-title").innerHTML = 'One edge, <em>three views</em>';
  get("workspace-description").textContent = "Follow the marked rind through the photograph, opacity, and cutout. Move the strip to read its boundary.";
  slider.value = String(244 / sample.width * 100);
  setSplit();
  setZoom(true);
  get("inspection-mark").hidden = false;
  stage.scrollLeft = frame.offsetLeft + 244 - stage.clientWidth / 2;
  stage.scrollTop = frame.offsetTop + 392 - stage.clientHeight / 2;
  stage.scrollIntoView({block:"center",behavior:"instant"});
  stage.focus({preventScroll:true});
  message("Marked rind at 100% pixels. Drag the strip across the ring to compare color and opacity.");
}

async function imageAt(url) {
  const image = new Image();
  image.src = url;
  await image.decode();
  return image;
}

async function readType(file) {
  const b = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  if (b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return "image/jpeg";
  if (b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47) return "image/png";
  if (String.fromCharCode(...b.slice(0, 4)) === "RIFF" && String.fromCharCode(...b.slice(8, 12)) === "WEBP") return "image/webp";
  throw new Error("Choose a PNG, JPEG, or WebP image.");
}

async function selectFile(file) {
  if (!file) return;
  const ticket = beginSelection();
  let url;
  try {
    if (!file.size) throw new Error("The selected file is empty.");
    if (file.size > 20 * 1024 * 1024) throw new Error("Choose an image no larger than 20 MiB.");
    const type = await readType(file);
    url = URL.createObjectURL(file);
    let image;
    try {
      image = await imageAt(url);
    } catch {
      throw new Error("The browser could not read this image. Try another file.");
    }
    if (image.naturalWidth * image.naturalHeight > 16_000_000) throw new Error("Choose an image with 16 megapixels or fewer.");
    if (ticket !== selection) return;
    const name = file.name || "clipboard." + type.split("/")[1];
    showSource({url, name, file, type, width: image.naturalWidth, height: image.naturalHeight, sample: false});
    url = null;
    await runCutout();
  } catch (error) {
    if (ticket === selection) message(error.message, true);
  } finally {
    discard(url);
  }
}

function waitForSlot(signal) {
  return new Promise((resolve, reject) => {
    signal.throwIfAborted();
    const timer = setTimeout(done, 650);
    signal.addEventListener("abort", cancelled, {once: true});
    function done() {
      signal.removeEventListener("abort", cancelled);
      resolve();
    }
    function cancelled() {
      clearTimeout(timer);
      reject(signal.reason);
    }
  });
}

async function requestCutout(source, body, signal) {
  const params = new URLSearchParams();
  if (!refine.checked) params.set("refine", "0");
  if (model.value === "detail") params.set("model", "detail");
  const url = "/api/cutout" + (params.size ? "?" + params : "");
  for (let attempt = 0; ; attempt++) {
    const response = await fetch(url, {
      method: "POST", headers: {"Content-Type": source.type}, body, signal,
    });
    if (response.status !== 429 || attempt >= 3) return response;
    await response.body?.cancel();
    await waitForSlot(signal);
  }
}

async function runCutout() {
  if (active) return;
  const source = current;
  const controller = new AbortController();
  const started = performance.now();
  active = controller;
  clearResult();
  message(model.value === "detail" ? "Processing with the fine-detail model…" : "Removing the background…");
  let url;
  try {
    let body = source.file;
    if (!body) {
      const sampleResponse = await fetch(source.url, {signal: controller.signal});
      if (!sampleResponse.ok) throw new Error("The sample photograph could not be opened.");
      body = await sampleResponse.blob();
    }
    const response = await requestCutout(source, body, controller.signal);
    if (!response.ok) {
      const details = await response.json().catch(() => null);
      throw new Error(details?.error || "Processing failed (" + response.status + "). Try again.");
    }
    const blob = await response.blob();
    if (blob.type !== "image/png") throw new Error("The engine returned an unreadable result.");
    url = URL.createObjectURL(blob);
    const image = await imageAt(url);
    if (image.naturalWidth !== source.width || image.naturalHeight !== source.height) {
      throw new Error("The output dimensions differ from the original image.");
    }
    if (active !== controller) return;
    rendered = url;
    result.src = url;
    matteProof.src = url;
    matteProof.hidden = false;
    url = null;
    result.hidden = false;
    setMode("compare");
    document.dispatchEvent(new Event("cutout:ready"));
    window.CutoutMotion?.resultReady();
    const elapsed = ((performance.now() - started) / 1000).toFixed(1);
    message(`Cutout ready in ${elapsed}s. Drag the strip to inspect the original, matte, and cutout.`);
    inspectSampleEdge();
  } catch (error) {
    if (active !== controller) return;
    const detail = error instanceof TypeError ? "The local server could not be reached. Check that it is running and try again." : error.message;
    message(detail, true);
  } finally {
    discard(url);
    if (active === controller) {
      active = null;
      updateControls();
    }
  }
}

async function loadSample() {
  const ticket = beginSelection();
  showSource(sample);
  message("Sample image loaded.");
  if (!refine.checked || model.value !== "fast") return;
  // Bundle the engine's PNG for this photograph so opening the editor is instant.
  const sampleResult = "/citrus-cutout.png";
  const samplePreview = "/citrus-preview.webp";
  try {
    await imageAt(samplePreview);
  } catch {
    return;
  }
  if (ticket !== selection || active || rendered || !refine.checked || model.value !== "fast") return;
  rendered = sampleResult;
  result.src = samplePreview;
  matteProof.src = samplePreview;
  matteProof.hidden = false;
  result.hidden = false;
  setMode("compare");
  document.dispatchEvent(new Event("cutout:ready"));
  updateControls();
  message("Sample preview. Drag the strip to inspect the original, matte, and cutout.");
  inspectSampleEdge();
}

get("open-image").addEventListener("click", () => picker.click());
get("drop-zone").addEventListener("click", () => picker.click());
picker.addEventListener("change", () => {
  selectFile(picker.files[0]);
  picker.value = "";
});
processButton.addEventListener("click", runCutout);
get("restore-sample").addEventListener("click", loadSample);
for (const setting of [model, refine]) {
  setting.addEventListener("change", () => {
    describeModel();
    if (rendered) runCutout();
  });
}
slider.addEventListener("input", setSplit);
zoom.addEventListener("click", () => {
  const actual = stage.dataset.zoom !== "actual";
  setZoom(actual);
  message(actual ? "Viewing at original pixel size. Scroll to inspect the image." : "Image fitted to the preview.");
});
for (const button of modeButtons) button.addEventListener("click", () => {
  const selectedMode = button.dataset.mode;
  setMode(selectedMode);
  message({original:"Original photograph. Choose Compare to inspect the boundary.", compare:"Drag the strip to inspect the original, matte, and cutout.", cutout:"Cutout preview. Try light and dark backgrounds to inspect the edge.", mask:"Opacity matte. White is opaque, black is transparent, and gray is partially opaque."}[selectedMode]);
});
for (const button of swatches) {
  button.addEventListener("click", () => {
    stage.dataset.bg = button.dataset.bg;
    for (const swatch of swatches) swatch.setAttribute("aria-pressed", String(swatch === button));
  });
}
window.addEventListener("paste", (event) => {
  const file = [...(event.clipboardData?.items || [])].find((item) => item.kind === "file" && item.type.startsWith("image/"))?.getAsFile();
  if (file) { event.preventDefault(); selectFile(file); }
});
function handlesFiles(event) {
  return Array.from(event.dataTransfer?.types || []).includes("Files");
}
window.addEventListener("dragenter", (event) => {
  if (!handlesFiles(event)) return;
  event.preventDefault();
  dragDepth++;
  document.body.classList.add("drag-active");
});
window.addEventListener("dragover", (event) => {
  if (handlesFiles(event)) { event.preventDefault(); event.dataTransfer.dropEffect = "copy"; }
});
window.addEventListener("dragleave", (event) => {
  if (!handlesFiles(event)) return;
  if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove("drag-active"); }
});
window.addEventListener("drop", (event) => {
  if (!handlesFiles(event)) return;
  event.preventDefault();
  dragDepth = 0;
  document.body.classList.remove("drag-active");
  selectFile(event.dataTransfer.files[0]);
});
get("help-open").addEventListener("click", () => get("help").showModal());
get("help-close").addEventListener("click", () => get("help").close());
loadSample();
