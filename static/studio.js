"use strict";
const get = id => document.getElementById(id);
const picker = get("file-picker");
const copyButton = get("copy-image");
const download = get("download");
let selection = 0;
let controller = null;
let sourceURL = null;
let resultURL = null;
let resultBlob = null;
let currentFile = null;
let copyVersion = 0;
let copyTimer = null;
let dragDepth = 0;

function message(text, error = false) {
  get("status").textContent = text;
  get("feedback").hidden = !text;
  get("feedback").dataset.error = String(error);
}
function updateActions() {
  copyButton.disabled = !resultBlob || Boolean(controller);
  download.setAttribute("aria-disabled", String(!resultBlob));
  download.tabIndex = resultBlob ? 0 : -1;
  if (!resultBlob) download.removeAttribute("href");
}
function clearResult() {
  ++copyVersion;
  clearTimeout(copyTimer);
  get("copy-label").textContent = "Copy image";
  if (resultURL) URL.revokeObjectURL(resultURL);
  resultURL = resultBlob = null;
  get("result").removeAttribute("src");
  get("result").hidden = true;
  download.removeAttribute("download");
  updateActions();
}
function setBusy(busy) {
  get("preview").setAttribute("aria-busy", String(busy));
  get("busy").hidden = !busy;
  updateActions();
}
function reset() {
  ++selection;
  controller?.abort();
  controller = null;
  clearResult();
  if (sourceURL) URL.revokeObjectURL(sourceURL);
  sourceURL = currentFile = null;
  get("original").removeAttribute("src");
  get("original").hidden = true;
  get("result-screen").hidden = true;
  get("upload-screen").hidden = false;
  get("back").hidden = get("add-another").hidden = true;
  document.body.dataset.screen = "upload";
  get("page-title").textContent = "Remove image background";
  get("upload-feedback").append(get("feedback"));
  get("retry").hidden = true;
  message("");
  setBusy(false);
  resetDrag();
  get("upload-image").focus();
}
async function imageAt(url) {
  const image = new Image();
  image.src = url;
  await image.decode();
  return image;
}
async function imageType(file) {
  const b = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  if (b[0] === 255 && b[1] === 216 && b[2] === 255) return "image/jpeg";
  if (b[0] === 137 && b[1] === 80 && b[2] === 78 && b[3] === 71) return "image/png";
  if (String.fromCharCode(...b.slice(0,4)) === "RIFF" && String.fromCharCode(...b.slice(8,12)) === "WEBP") return "image/webp";
  throw new Error("Choose a PNG, JPG or WebP image.");
}
async function selectFile(file) {
  if (!file) return;
  const ticket = ++selection;
  controller?.abort();
  controller = null;
  setBusy(false);
  let url;
  try {
    if (!file.size) throw new Error("This file is empty. Choose another image.");
    if (file.size > 20 * 1024 * 1024) throw new Error("Choose an image up to 20 MiB.");
    const type = await imageType(file);
    url = URL.createObjectURL(file);
    let image;
    try { image = await imageAt(url); }
    catch { throw new Error("This image could not be opened. Try another file."); }
    if (image.naturalWidth * image.naturalHeight > 16000000) throw new Error("Choose an image up to 16 megapixels.");
    if (ticket !== selection) return;
    clearResult();
    if (sourceURL) URL.revokeObjectURL(sourceURL);
    sourceURL = url;
    url = null;
    currentFile = {file, type, width:image.naturalWidth, height:image.naturalHeight};
    get("original").src = sourceURL;
    get("original").hidden = false;
    document.body.dataset.screen = "result";
    get("page-title").textContent = "Your cutout";
    get("upload-screen").hidden = true;
    get("result-screen").hidden = false;
    get("back").hidden = get("add-another").hidden = false;
    get("result-feedback").append(get("feedback"));
    get("workspace").focus({preventScroll:true});
    window.scrollTo({top:0,behavior:"instant"});
    await processImage(ticket);
  } catch (error) {
    if (ticket === selection) message(error.message, true);
  } finally {
    if (url) URL.revokeObjectURL(url);
  }
}
function waitForSlot(signal) {
  return new Promise((resolve,reject) => {
    signal.throwIfAborted();
    const done = () => { signal.removeEventListener("abort",cancel); resolve(); };
    const timer = setTimeout(done,650);
    const cancel = () => { clearTimeout(timer); reject(signal.reason); };
    signal.addEventListener("abort",cancel,{once:true});
  });
}
async function processImage(ticket = selection) {
  if (!currentFile || controller) return;
  const source = currentFile;
  const active = new AbortController();
  controller = active;
  get("retry").hidden = true;
  message("");
  setBusy(true);
  let url;
  try {
    let response;
    for (let attempt = 0; ; attempt++) {
      response = await fetch("/api/cutout",{method:"POST",headers:{"Content-Type":source.type},body:source.file,signal:active.signal});
      if (response.status !== 429 || attempt >= 3) break;
      await response.body?.cancel();
      await waitForSlot(active.signal);
    }
    if (!response.ok) {
      const details = await response.json().catch(() => null);
      throw new Error(details?.error || "Background removal failed. Try again.");
    }
    const blob = await response.blob();
    if (blob.type !== "image/png") throw new Error("The result could not be opened. Try again.");
    url = URL.createObjectURL(blob);
    const image = await imageAt(url);
    if (image.naturalWidth !== source.width || image.naturalHeight !== source.height) throw new Error("The result size did not match the image. Try again.");
    if (ticket !== selection || controller !== active) return;
    resultBlob = blob;
    resultURL = url;
    url = null;
    get("result").src = resultURL;
    get("result").hidden = false;
    get("original").hidden = true;
    download.href = resultURL;
    download.download = (source.file.name || "image").replace(/\.[^.]+$/,"") + "-cutout.png";
    get("page-title").textContent = "Background removed";
  } catch (error) {
    if (ticket !== selection || controller !== active) return;
    message(error instanceof TypeError ? "The server could not be reached. Try again." : error.message,true);
    get("retry").hidden = false;
  } finally {
    if (url) URL.revokeObjectURL(url);
    if (controller === active) { controller = null; setBusy(false); }
  }
}
async function pasteImage() {
  const ticket = selection;
  const shortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘V" : "Ctrl+V";
  if (!navigator.clipboard?.read) { message(`Press ${shortcut} to paste an image, or add a file.`); return; }
  try {
    const items = await navigator.clipboard.read();
    for (const item of items) {
      const type = item.types.find(type => ["image/png","image/jpeg","image/webp"].includes(type));
      if (!type) continue;
      const blob = await item.getType(type);
      if (ticket !== selection) return;
      await selectFile(new File([blob],"pasted-image." + (type === "image/jpeg" ? "jpg" : type.split("/")[1]),{type}));
      return;
    }
    if (ticket === selection) message("Copy an image first, then paste it here.",true);
  } catch {
    if (ticket === selection) message(`Press ${shortcut} to paste an image, or add a file.`);
  }
}
copyButton.addEventListener("click",async () => {
  if (!resultBlob || controller) return;
  if (!navigator.clipboard?.write || typeof ClipboardItem === "undefined") {
    message("Copying images is unavailable in this browser. Use Download PNG instead.",true);
    return;
  }
  const version = ++copyVersion;
  copyButton.disabled = true;
  get("copy-label").textContent = "Copying…";
  try {
    // Start the write inside the click activation and supply the actual PNG blob.
    await navigator.clipboard.write([new ClipboardItem({"image/png":resultBlob})]);
    if (version !== copyVersion) return;
    get("copy-label").textContent = "Copied";
    message("Image copied");
    copyTimer = setTimeout(() => {
      if (version !== copyVersion) return;
      get("copy-label").textContent = "Copy image";
      if (get("status").textContent === "Image copied") message("");
    },2000);
  } catch {
    if (version !== copyVersion) return;
    get("copy-label").textContent = "Copy image";
    message("Copy was blocked. Allow clipboard access, or use Download PNG.",true);
  } finally {
    if (version === copyVersion) updateActions();
  }
});
get("back").addEventListener("click",reset);
get("upload-image").addEventListener("click",() => picker.click());
get("open-image").addEventListener("click",() => picker.click());
get("paste-image").addEventListener("click",pasteImage);
get("paste-another").addEventListener("click",pasteImage);
get("retry").addEventListener("click",() => processImage());
document.querySelector(".brand").addEventListener("click",event => { event.preventDefault(); reset(); });
picker.addEventListener("change",() => { selectFile(picker.files[0]); picker.value = ""; });
window.addEventListener("paste",event => {
  const file = [...(event.clipboardData?.items || [])].find(item => item.kind === "file" && item.type.startsWith("image/"))?.getAsFile();
  if (file) { event.preventDefault(); selectFile(file); }
});
function handlesFiles(event) { return [...(event.dataTransfer?.types || [])].includes("Files"); }
function resetDrag() { dragDepth = 0; document.body.classList.remove("drag-active"); }
window.addEventListener("dragenter",event => {
  if (!handlesFiles(event)) return;
  event.preventDefault(); ++dragDepth; document.body.classList.add("drag-active");
});
window.addEventListener("dragover",event => {
  if (!handlesFiles(event)) return;
  event.preventDefault(); event.dataTransfer.dropEffect = "copy"; document.body.classList.add("drag-active");
});
window.addEventListener("dragleave",event => {
  if (!document.body.classList.contains("drag-active")) return;
  if (--dragDepth <= 0 || (event.relatedTarget === null && (event.clientX <= 0 || event.clientY <= 0 || event.clientX >= innerWidth || event.clientY >= innerHeight))) resetDrag();
});
window.addEventListener("drop",event => {
  const types = [...(event.dataTransfer?.types || [])];
  if (!handlesFiles(event)) {
    if (types.includes("text/uri-list")) { event.preventDefault(); resetDrag(); message("Drop an image file, or add a file.",true); }
    return;
  }
  event.preventDefault(); resetDrag();
  if (event.dataTransfer.files.length !== 1) { message("Add one image at a time.",true); return; }
  selectFile(event.dataTransfer.files[0]);
});
window.addEventListener("dragend",resetDrag);
window.addEventListener("blur",resetDrag);
document.addEventListener("visibilitychange",() => { if (document.hidden) resetDrag(); });
