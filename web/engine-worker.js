import {resizeMask,refineRGBA,predictionMask,uncertainMask} from './matting.js';
import {reconcileRGBA} from './reconcile.js';
let manifestPromise=null;
let loaded=null;
let loading=null;
let attemptedRuntime=null;
const now=()=>performance.now();
const hex=bytes=>[...new Uint8Array(bytes)].map(b=>b.toString(16).padStart(2,'0')).join('');
const assetURL=path=>new URL(path,import.meta.url).href;
async function manifest(){return manifestPromise??=fetch(assetURL('./engine-manifest.json')).then(r=>{if(!r.ok)throw Error('The engine files are unavailable. Reload and try again.');return r.json();});}
async function loadAsset(spec,progress){
 const all=new Uint8Array(spec.bytes);let done=0;
 let cache=null;try{cache=await caches.open('cutout-engine-v2');}catch{}
 for(const part of spec.parts){
  const url=assetURL(part.url);
  let response=null;try{response=await cache?.match(url);}catch{}
  let bytes=response?new Uint8Array(await response.arrayBuffer()):null;
  if(bytes&&(bytes.length!==(part.downloadBytes||part.bytes)||hex(await crypto.subtle.digest('SHA-256',bytes))!==(part.downloadSha256||part.sha256))){try{await cache?.delete(url);}catch{}bytes=null;}
  if(!bytes){
   response=await fetch(url);if(!response.ok)throw Error('The engine download was interrupted. Try again.');
   bytes=new Uint8Array(await response.arrayBuffer());
   if(bytes.length!==(part.downloadBytes||part.bytes)||hex(await crypto.subtle.digest('SHA-256',bytes))!==(part.downloadSha256||part.sha256))throw Error('An engine file failed its integrity check. Reload and try again.');
   try{await cache?.put(url,new Response(bytes,{headers:{'Content-Type':'application/octet-stream'}}));}catch{}
  }
  if(part.encoding==='gzip')bytes=new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
  if(bytes.length!==part.bytes||hex(await crypto.subtle.digest('SHA-256',bytes))!==part.sha256)throw Error('An engine file failed to decompress correctly. Reload and try again.');
  all.set(bytes,done);done+=bytes.length;progress?.(Math.round(100*done/spec.bytes));
 }
 return all;
}
async function initialize(backend,progress){
 progress('Preparing background removal');
 const files=await manifest();
 let gpu=false;
 if(backend!=='wasm'&&backend!=='fast'&&navigator.gpu){const adapter=await navigator.gpu.requestAdapter().catch(()=>null);gpu=!!adapter?.features.has('shader-f16');}
 const runtime=gpu?'gpu':'cpu';const model=backend==='fast'?'fast':gpu?'detailGpu':'detailCpu';
 attemptedRuntime=runtime;
 const ort=await import(assetURL('./runtime/'+runtime+'.js'));
 ort.env.logLevel='error';
 ort.env.wasm.numThreads=gpu?1:crossOriginIsolated?Math.min(4,navigator.hardwareConcurrency||2):1;
 ort.env.wasm.wasmPaths={mjs:assetURL(files.runtimes[runtime].module)};
 ort.env.wasm.wasmBinary=await loadAsset(files.runtimes[runtime],percent=>progress('Preparing background removal '+Math.round(percent*.2)+'%'));
 const bytes=await loadAsset(files.models[model],percent=>progress('Preparing background removal '+Math.round(20+percent*.8)+'%'));
 progress('Preparing background removal');
 const session=await ort.InferenceSession.create(bytes,{executionProviders:[gpu?'webgpu':'wasm'],graphOptimizationLevel:'all',enableCpuMemArena:false,enableMemPattern:false});
 return{ort,session,backend:gpu?'webgpu':'wasm',model,size:files.models[model].inputSize};
}
async function getEngine(backend,progress){
 if(loaded&&(backend==='auto'||backend===loaded.requested))return loaded;
 if(loaded){await loaded.session.release();loaded=null;}
 if(!loading)loading=initialize(backend,progress).then(engine=>({...engine,requested:backend}));
 try{loaded=await loading;return loaded;}finally{loading=null;}
}
async function compactSupport(engine,canvas,rgba,width,height){
 const {ort}=engine;
 if(!engine.aux){const files=await manifest();const bytes=await loadAsset(files.models.fast);engine.aux=await ort.InferenceSession.create(bytes,{executionProviders:['wasm'],graphOptimizationLevel:'all'});}
 const small=new OffscreenCanvas(320,320),ctx=small.getContext('2d',{willReadFrequently:true});ctx.imageSmoothingQuality='high';ctx.drawImage(canvas,0,0,320,320);
 const pixels=ctx.getImageData(0,0,320,320).data,input=new Float32Array(3*320*320),plane=320*320;let max=1;
 for(let i=0;i<pixels.length;i+=4)max=Math.max(max,pixels[i],pixels[i+1],pixels[i+2]);
 for(let p=0;p<plane;p++){input[p]=(pixels[p*4]/max-.485)/.229;input[p+plane]=(pixels[p*4+1]/max-.456)/.224;input[p+plane*2]=(pixels[p*4+2]/max-.406)/.225;}
 const tensor=new ort.Tensor('float32',input,[1,3,320,320]);let outputs;
 try{outputs=await engine.aux.run({[engine.aux.inputNames[0]]:tensor});}finally{tensor.dispose();}
 const mask=predictionMask(outputs[engine.aux.outputNames[0]].data);
 for(const value of Object.values(outputs))value.dispose();
 return refineRGBA(rgba,resizeMask(mask,320,width,height),width,height);
}
async function process(file,backend,progress){
 const start=now();
 const bitmap=await createImageBitmap(file,{imageOrientation:'from-image'});
 const width=bitmap.width,height=bitmap.height;
 if(!width||!height||width*height>16000000){bitmap.close();throw Error('Choose an image up to 16 megapixels.');}
 const canvas=new OffscreenCanvas(width,height),ctx=canvas.getContext('2d',{willReadFrequently:true});
 ctx.drawImage(bitmap,0,0);const original=ctx.getImageData(0,0,width,height);
 let transparent=true;for(let i=3;i<original.data.length;i+=4)if(original.data[i]){transparent=false;break;}
 if(transparent){bitmap.close();original.data.fill(0);ctx.putImageData(original,0,0);return{blob:await canvas.convertToBlob({type:'image/png'}),stats:{backend:'none',model:'transparent',width,height,totalMs:now()-start}};}
 const initStart=now();const engine=await getEngine(backend,progress);const initMs=now()-initStart;
 const {ort,session,size}=engine;
 progress('Removing background');
 const small=new OffscreenCanvas(size,size),context=small.getContext('2d',{willReadFrequently:true});
 context.fillStyle='rgb(127,127,127)';context.fillRect(0,0,size,size);context.imageSmoothingQuality='high';context.drawImage(bitmap,0,0,size,size);bitmap.close();
 const pixels=context.getImageData(0,0,size,size).data,input=new Float32Array(3*size*size),plane=size*size;
 let scale=255;
 if(engine.model==='fast'){scale=1;for(let i=0;i<pixels.length;i+=4)scale=Math.max(scale,pixels[i],pixels[i+1],pixels[i+2]);}
 for(let p=0;p<plane;p++){input[p]=(pixels[p*4]/scale-.485)/.229;input[p+plane]=(pixels[p*4+1]/scale-.456)/.224;input[p+2*plane]=(pixels[p*4+2]/scale-.406)/.225;}
 const tensor=new ort.Tensor('float32',input,[1,3,size,size]);let outputs;
 const inferStart=now();
 try{outputs=await session.run({[session.inputNames[0]]:tensor});}finally{tensor.dispose();}
 const inferenceMs=now()-inferStart;
 const output=outputs[session.outputNames[0]],coarse=predictionMask(output.data,engine.model!=='fast');
 for(const tensor of Object.values(outputs))tensor.dispose();
 if(backend==='auto'&&engine.backend==='webgpu'&&uncertainMask(coarse))throw Error('The accelerated mask is uncertain.');
 const refineStart=now();const mask=resizeMask(coarse,size,width,height);let rgba=refineRGBA(original.data,mask,width,height),restoredRegions=0;
 let opaque=true;for(let i=3;i<original.data.length;i+=4)if(original.data[i]!==255){opaque=false;break;}
 if(engine.backend==='webgpu'&&opaque){const compact=await compactSupport(engine,canvas,original.data,width,height);const merged=reconcileRGBA(original.data,compact,rgba,width,height);rgba=merged.rgba;restoredRegions=merged.restored;}
 const refinementMs=now()-refineStart;
 ctx.putImageData(new ImageData(rgba,width,height),0,0);const encodeStart=now();const blob=await canvas.convertToBlob({type:'image/png'});
 return{blob,stats:{backend:engine.backend,model:engine.model,restoredRegions,fallback:engine.fallback||null,width,height,initMs,inferenceMs,refinementMs,encodeMs:now()-encodeStart,totalMs:now()-start}};
}
self.onmessage=async({data:{id,file,backend='auto'}})=>{
 const progress=text=>self.postMessage({id,type:'progress',text});
 try{const result=await process(file,backend,progress);self.postMessage({id,type:'result',...result});}
 catch(error){self.postMessage({id,type:'error',message:error.message||'Background removal failed. Try a smaller image.',retryBackend:backend==='fast'?null:attemptedRuntime==='gpu'?'wasm':'fast'});}
};
