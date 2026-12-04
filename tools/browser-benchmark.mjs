import {chromium} from 'playwright';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
const args=Object.fromEntries(process.argv.slice(2).map(s=>{const at=s.indexOf('=');return[s.slice(0,at).replace(/^--/,''),s.slice(at+1)];}));
if(!args.inputs||!args.out)throw Error('Use --inputs=DIR --out=DIR [--url=http://127.0.0.1:8787] [--backend=webgpu] [--count=27]');
const input=path.resolve(args.inputs),out=path.resolve(args.out);await mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'msedge',headless:true});
const results=[],network=[];
try{
 const page=await browser.newPage();page.setDefaultTimeout(240000);
 page.on('request',r=>network.push({method:r.method(),url:r.url()}));
 page.on('pageerror',e=>console.log('Page error:',e.message));
 await page.goto(args.url||'http://127.0.0.1:8787/');
 const environment=await page.evaluate(async()=>{const a=await navigator.gpu?.requestAdapter();return{userAgent:navigator.userAgent,crossOriginIsolated,hardwareConcurrency:navigator.hardwareConcurrency,adapter:a?{vendor:a.info.vendor,architecture:a.info.architecture}:null};});
 console.log(JSON.stringify({environment}));
 const count=Number(args.count||27);
 if(args.warmup){
  const source=await readFile(path.join(input,args.warmup));
  const stats=await page.evaluate(async({base64,backend})=>{const {removeBackground}=await import('/engine-client.js');return(await removeBackground(new Blob([Uint8Array.from(atob(base64),c=>c.charCodeAt(0))],{type:'image/png'}),{backend})).stats;},{base64:source.toString('base64'),backend:args.backend||'webgpu'});
  console.log(JSON.stringify({warmup:args.warmup,stats}));
 }
 for(let i=1;i<=count;i++){
  const name=`GT${String(i).padStart(2,'0')}.png`;const source=await readFile(path.join(input,name));
  const result=await page.evaluate(async({base64,backend})=>{
   const {removeBackground}=await import('/engine-client.js');
   const file=new Blob([Uint8Array.from(atob(base64),c=>c.charCodeAt(0))],{type:'image/png'});
   const {blob,stats}=await removeBackground(file,{backend});
   const bytes=new Uint8Array(await blob.arrayBuffer());let binary='';for(let n=0;n<bytes.length;n+=32768)binary+=String.fromCharCode(...bytes.subarray(n,n+32768));
   return{stats,png:btoa(binary)};
  },{base64:source.toString('base64'),backend:args.backend||'webgpu'});
  const png=Buffer.from(result.png,'base64');await writeFile(path.join(out,name),png);
  const row={image:name,sourceSha256:createHash('sha256').update(source).digest('hex'),outputSha256:createHash('sha256').update(png).digest('hex'),bytes:png.length,...result.stats};
  results.push(row);console.log(JSON.stringify(row));
  await writeFile(path.join(out,'results.json'),JSON.stringify({environment,results,network},null,2));
 }
 if(network.some(r=>r.method!=='GET'||new URL(r.url).origin!==new URL(args.url||'http://127.0.0.1:8787').origin))throw Error('Unexpected upload or external request during static inference');
 console.log(JSON.stringify({complete:true,images:results.length,onlySameOriginGET:true}));
}finally{await browser.close();}
