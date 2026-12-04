import {chromium} from 'playwright';
import axe from 'axe-core';
import assert from 'node:assert/strict';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
const origin=process.env.TEST_ORIGIN||'http://127.0.0.1:8765';
const out=path.resolve('.jury/engine-v2/workflow');await mkdir(out,{recursive:true});
const source=path.resolve('static/citrus.jpg');
const browser=await chromium.launch({channel:process.platform==='win32'?'msedge':undefined,headless:true});
try{
 const page=await browser.newPage({viewport:{width:1440,height:900},acceptDownloads:true});
 page.setDefaultTimeout(120000);const errors=[],requests=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>requests.push({method:r.method(),url:r.url()}));
 await page.addInitScript(()=>{
  window.__writes=[];window.__denied=false;window.__paste=null;
  window.__clipboard={async write(items){if(window.__denied)throw new DOMException('Denied','NotAllowedError');const blob=await items[0].getType('image/png');window.__writes.push(Array.from(new Uint8Array(await blob.arrayBuffer())));},async read(){return window.__paste?[new ClipboardItem({'image/png':new Blob([Uint8Array.from(window.__paste)],{type:'image/png'})})]:[];}};
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:window.__clipboard});
 });
 await page.goto(origin);
 assert.equal(await page.evaluate(()=>crossOriginIsolated),true);
 assert.equal(await page.getByText('How it works',{exact:true}).count(),0);
 assert.equal(await page.locator('#copy-image').isEnabled(),false);
 await page.evaluate(axe.source);const uploadAxe=await page.evaluate(async()=>{const r=await axe.run();return r.violations.map(v=>v.id);});assert.deepEqual(uploadAxe,[]);
 await page.screenshot({path:path.join(out,'desktop-upload.png'),fullPage:true});
 const data=await readFile(source);
 const dt=await page.evaluateHandle(base64=>{const dt=new DataTransfer();dt.items.add(new File([Uint8Array.from(atob(base64),c=>c.charCodeAt(0))],'citrus.jpg',{type:'image/jpeg'}));return dt;},data.toString('base64'));
 await page.dispatchEvent('.app-header','dragenter',{dataTransfer:dt});assert(await page.locator('#drop-overlay').isVisible());
 await page.dispatchEvent('.app-header','drop',{dataTransfer:dt});await page.locator('#download[aria-disabled=false]').waitFor();
 assert.equal(await page.locator('#drop-overlay').isVisible(),false);await page.screenshot({path:path.join(out,'desktop-result.png'),fullPage:true});
 const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#download').click()]);await download.saveAs(path.join(out,'actual-cutout.png'));
 const png=await readFile(path.join(out,'actual-cutout.png'));assert.equal(png.readUInt32BE(16),1280);assert.equal(png.readUInt32BE(20),856);
 await page.locator('#copy-image').click();await page.getByRole('button',{name:'Copied',exact:true}).waitFor();assert.deepEqual(Buffer.from(await page.evaluate(()=>window.__writes[0])),png);
 await page.evaluate(()=>window.__denied=true);await page.locator('#copy-image').click();await page.getByText('Copy was blocked',{exact:false}).waitFor();assert.equal(await page.locator('#download').getAttribute('aria-disabled'),'false');
 await page.evaluate(()=>window.__denied=false);
 const resultAxe=await page.evaluate(async()=>{const r=await axe.run();return r.violations.map(v=>v.id);});assert.deepEqual(resultAxe,[]);
 for(const width of [390,320]){await page.setViewportSize({width,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert(await page.locator('#copy-image').isVisible());assert(await page.locator('#download').isVisible());await page.screenshot({path:path.join(out,`phone-${width}.png`),fullPage:true});}
 await page.setViewportSize({width:1440,height:900});
 // Measure the same three warmed originals as the retained Python timing check.
 const timings=[];const inputs=process.env.BENCH_INPUTS;
 if(inputs){for(let i=1;i<=3;i++){const name=`GT${String(i).padStart(2,'0')}.png`,base64=(await readFile(path.join(inputs,name))).toString('base64');
  const stats=await page.evaluate(async base64=>{const {removeBackground}=await import('/engine-client.js');const blob=new Blob([Uint8Array.from(atob(base64),c=>c.charCodeAt(0))],{type:'image/png'});return(await removeBackground(blob)).stats;},base64);timings.push({image:name,...stats});}}
 const [chooser]=await Promise.all([page.waitForEvent('filechooser'),page.locator('#open-image').click()]);await chooser.setFiles([]);assert(await page.locator('#result-screen').isVisible());
 // A real image decode is held at the engine download, then Back must cancel it.
 await page.locator('#file-picker').setInputFiles(source);await page.locator('#busy').waitFor({state:'visible'});const backStart=Date.now();await page.locator('#back').click();const backMs=Date.now()-backStart;
 assert(await page.locator('#upload-screen').isVisible());assert.equal(await page.locator('#result').getAttribute('src'),null);assert.equal(await page.locator('#upload-image').evaluate(e=>e===document.activeElement),true);
 await page.locator('#file-picker').setInputFiles({name:'invalid.txt',mimeType:'text/plain',buffer:Buffer.from('bad')});await page.getByText('Choose a PNG, JPG or WebP image.',{exact:true}).waitFor();
 // A transparent image needs no model or runtime download.
 const blank=await browser.newPage();const blankRequests=[];blank.on('request',r=>blankRequests.push(r.url()));await blank.goto(origin);await blank.emulateMedia({reducedMotion:'reduce'});
 const empty=await blank.evaluate(async()=>{const canvas=new OffscreenCanvas(4,4);canvas.getContext('2d');return Array.from(new Uint8Array(await(await canvas.convertToBlob({type:'image/png'})).arrayBuffer()));});
 const noModel=await blank.evaluate(async bytes=>{const {removeBackground}=await import('/engine-client.js');const result=await removeBackground(new Blob([Uint8Array.from(bytes)],{type:'image/png'}));return{stats:result.stats,bytes:Array.from(new Uint8Array(await result.blob.arrayBuffer()))};},empty);
 assert.equal(noModel.stats.model,'transparent');assert(!blankRequests.some(url=>/engine-manifest|\/runtime\/|\/assets\//.test(url)));
 await page.evaluate(bytes=>window.__paste=bytes,empty);await page.locator('#paste-image').click();await page.locator('#download[aria-disabled=false]').waitFor();assert(await page.locator('#result-screen').isVisible());
 await page.evaluate(bytes=>window.__paste=bytes,empty);const previous=await page.locator('#result').getAttribute('src');await page.locator('#paste-another').click();await page.waitForFunction(src=>document.getElementById('result').getAttribute('src')!==src&&document.getElementById('download').getAttribute('aria-disabled')==='false',previous);
 assert.deepEqual(errors,[]);assert(!requests.some(r=>r.method!=='GET'||new URL(r.url).origin!==origin));
 const report={onlySameOriginGET:true,actualBrowserInference:true,uploadAxe,resultAxe,copyPngMatchesDownload:true,copyDeniedFallback:true,clipboard:'mocked read/write; OS clipboard untouched',backCancels:true,backMs,addChooserAndPaste:true,transparentImageSkipsModels:true,mobileWidths:[390,320],noOverflow:true,errors,timings,download:{bytes:png.length,sha256:createHash('sha256').update(png).digest('hex')}};
 await writeFile(path.join(out,'result.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
}finally{await browser.close();}
