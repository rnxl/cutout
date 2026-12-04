import {build} from 'esbuild';
import {createHash} from 'node:crypto';
import {createReadStream, createWriteStream} from 'node:fs';
import {mkdir, readFile, writeFile, copyFile, readdir, stat, rename, rm} from 'node:fs/promises';
import {Readable} from 'node:stream';
import {pipeline} from 'node:stream/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {gzipSync} from 'node:zlib';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const dist=path.join(root,'dist');
const publicURL=process.env.PUBLIC_URL||process.env.PUBLIC_ORIGIN;
let site;
if(publicURL){site=new URL(publicURL);if(site.protocol!=='https:'||site.username||site.password||site.search||site.hash)throw Error('PUBLIC_URL must be an HTTPS site URL');if(!site.pathname.endsWith('/'))site.pathname+='/';}
const basePath=site?.pathname||'/';
const chunkSize=16*1024*1024;
const revision='d0b0c299a1d10b0a57b04d0f1f6088d5c0d6ebf2';
const base=`https://huggingface.co/h143N/birefnet-lite-512-chunked/resolve/${revision}/`;
const specs={
  detailGpu:{file:'birefnet-1024-webgpu-fp16.onnx',inputSize:1024,url:'https://huggingface.co/wonfy/BiRefNet_lite-ONNX-webgpu/resolve/c40eaa22fb1af9edcf75c7b79d25ed8a8e901140/onnx/model_fp16.onnx',bytes:123210389,sha256:'2290313b335cfdb867eefac47b46aa2b225793fc3deb4da8dbc86e71e9cff2d7'},
  detailCpu:{file:'birefnet-512-fp32.onnx',url:base+'onnx/model.onnx',bytes:193268476,sha256:'16f6a4f726ff851eb6b50b56daf54c426c836a7372f44df21b2065af2d915d23'},
  fast:{file:'u2netp.onnx',url:'https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx',bytes:4574861,sha256:'309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8'},
};
const digest=buffer=>createHash('sha256').update(buffer).digest('hex');
async function fileDigest(file){const hash=createHash('sha256');for await(const b of createReadStream(file))hash.update(b);return hash.digest('hex');}
async function acquire(spec){
  const file=path.join(root,'models',spec.file);await mkdir(path.dirname(file),{recursive:true});
  let valid=false;try{valid=(await stat(file)).size===spec.bytes&&await fileDigest(file)===spec.sha256;}catch{}
  if(!valid){
    console.log('Downloading verified model:',spec.file);
    const response=await fetch(spec.url);if(!response.ok)throw Error(`Model download failed: ${response.status}`);
    const temp=file+'.part';await pipeline(Readable.fromWeb(response.body),createWriteStream(temp));
    if((await stat(temp)).size!==spec.bytes||await fileDigest(temp)!==spec.sha256)throw Error('Model integrity check failed: '+spec.file);
    await rename(temp,file);
  }
  return file;
}
async function shards(file,label){
  const all=await readFile(file);const parts=[];
  for(let offset=0;offset<all.length;offset+=chunkSize){
    const bytes=all.subarray(offset,offset+chunkSize);const hash=digest(bytes),encoded=gzipSync(bytes,{level:9}),encodedHash=digest(encoded);
    const relative=`assets/${label}-${parts.length}-${encodedHash.slice(0,16)}.bin.gz`;
    await writeFile(path.join(dist,relative),encoded);
    parts.push({url:relative,bytes:bytes.length,sha256:hash,encoding:'gzip',downloadBytes:encoded.length,downloadSha256:encodedHash});
  }
  return{bytes:all.length,sha256:digest(all),downloadBytes:parts.reduce((n,p)=>n+p.downloadBytes,0),parts};
}
if(path.dirname(dist)!==root||path.basename(dist)!=='dist')throw Error('Invalid build target');
await rm(dist,{recursive:true,force:true});
await mkdir(path.join(dist,'assets'),{recursive:true});await mkdir(path.join(dist,'runtime'),{recursive:true});await mkdir(path.join(dist,'licenses'),{recursive:true});
for(const name of ['index.html','app.css','favicon.svg'])await copyFile(path.join(root,'static',name),path.join(dist,name));
await mkdir(path.join(dist,'fonts'),{recursive:true});
for(const name of await readdir(path.join(root,'static/fonts')))await copyFile(path.join(root,'static/fonts',name),path.join(dist,'fonts',name));
const common={bundle:true,format:'esm',platform:'browser',target:'es2022',minify:true,legalComments:'linked',conditions:['onnxruntime-web-use-extern-wasm']};
await build({...common,entryPoints:[path.join(root,'static/studio.js'),path.join(root,'static/engine-client.js')],outdir:dist,external:['./engine-client.js']});
await build({...common,entryPoints:[path.join(root,'web/engine-worker.js')],outfile:path.join(dist,'engine-worker.js')});
for(const kind of ['gpu','cpu'])await build({...common,stdin:{contents:`export * from 'onnxruntime-web/${kind==='gpu'?'webgpu':'wasm'}';`,resolveDir:root},outfile:path.join(dist,'runtime',kind+'.js')});
const ortDir=path.join(root,'node_modules/onnxruntime-web/dist');
const manifest={version:2,runtimeVersion:'1.31.1',models:{},runtimes:{}};
for(const [key,spec] of Object.entries(specs))manifest.models[key]={...await shards(await acquire(spec),key),inputSize:spec.inputSize||(key==='fast'?320:512),source:spec.url};
for(const [key,suffix] of [['gpu','.asyncify'],['cpu','']]){
  const stem='ort-wasm-simd-threaded'+suffix;
  await copyFile(path.join(ortDir,stem+'.mjs'),path.join(dist,'runtime',stem+'.mjs'));
  manifest.runtimes[key]={...await shards(path.join(ortDir,stem+'.wasm'),'ort-1.31.1-'+key),module:'runtime/'+stem+'.mjs'};
}
await writeFile(path.join(dist,'engine-manifest.json'),JSON.stringify(manifest));
for(const name of await readdir(path.join(root,'third_party')))await copyFile(path.join(root,'third_party',name),path.join(dist,'licenses',name));
await writeFile(path.join(dist,'404.html'),`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Page not found | Cutout</title><link rel="stylesheet" href="${basePath}app.css"><main id="workspace"><h1>Page not found</h1><p class="not-found-message"><a href="${basePath}">Back to Cutout</a></p></main></html>`);
await writeFile(path.join(dist,'robots.txt'),'User-agent: *\nAllow: /\n'+(site?`Sitemap: ${site.href}sitemap.xml\n`:''));
await writeFile(path.join(dist,'.nojekyll'),'');
await writeFile(path.join(dist,'_headers'),`/*
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Embedder-Policy: require-corp
  Cross-Origin-Resource-Policy: same-origin
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Content-Security-Policy: default-src 'self'; script-src 'self' 'wasm-unsafe-eval' blob:; worker-src 'self' blob:; connect-src 'self' blob:; img-src 'self' blob: data:; style-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
  Cache-Control: no-cache
/assets/*
  Cache-Control: public, max-age=31536000, immutable
`);
if(site){let html=await readFile(path.join(dist,'index.html'),'utf8');html=html.replace('</head>',`<link rel="canonical" href="${site.href}">\n</head>`);await writeFile(path.join(dist,'index.html'),html);await writeFile(path.join(dist,'sitemap.xml'),`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>${site.href}</loc></url></urlset>`);}
let count=0,total=0,max=0;
async function verify(dir){for(const entry of await readdir(dir,{withFileTypes:true})){const file=path.join(dir,entry.name);if(entry.isDirectory())await verify(file);else{const bytes=(await stat(file)).size;if(bytes>25*1024*1024)throw Error('Cloudflare Pages asset exceeds 25 MiB: '+file);count++;total+=bytes;max=Math.max(max,bytes);}}}
await verify(dist);console.log(JSON.stringify({output:'dist',files:count,bytes:total,largestAsset:max,backend:'static browser inference; no Functions or upload API'}));
