import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,readdir,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
import path from 'node:path';
const root=path.resolve('dist');
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
test('every deployed file fits Cloudflare Pages limits',async()=>{
 async function walk(dir){for(const item of await readdir(dir,{withFileTypes:true})){const file=path.join(dir,item.name);if(item.isDirectory())await walk(file);else assert((await stat(file)).size<=25*1024*1024,file);}}
 await walk(root);
});
test('compressed model and runtime shards reconstruct verified originals',async()=>{
 const manifest=JSON.parse(await readFile(path.join(root,'engine-manifest.json'),'utf8'));
 for(const spec of [...Object.values(manifest.models),...Object.values(manifest.runtimes)]){
  const full=createHash('sha256');let total=0;
  for(const part of spec.parts){
   const file=path.resolve(root,'.'+part.url);assert(file.startsWith(root+path.sep));
   const encoded=await readFile(file);assert.equal(encoded.length,part.downloadBytes);assert.equal(hash(encoded),part.downloadSha256);
   const raw=gunzipSync(encoded);assert.equal(raw.length,part.bytes);assert.equal(hash(raw),part.sha256);full.update(raw);total+=raw.length;
  }
  assert.equal(total,spec.bytes);assert.equal(full.digest('hex'),spec.sha256);
 }
});
test('production requests cross-origin isolation and a local-only content policy',async()=>{
 const headers=await readFile(path.join(root,'_headers'),'utf8');
 assert.match(headers,/Cross-Origin-Opener-Policy: same-origin/);assert.match(headers,/Cross-Origin-Embedder-Policy: require-corp/);
 assert.match(headers,/connect-src 'self' blob:/);assert.match(headers,/wasm-unsafe-eval/);
});
test('deploy output contains the simple app and no Python or Pages Functions',async()=>{
 const names=await readdir(root);assert(!names.some(name=>name.endsWith('.py')||name==='functions'||name==='_worker.js'));
 const html=await readFile(path.join(root,'index.html'),'utf8');assert.match(html,/Images stay on your device/);assert.match(html,/Copy image/);
 assert(!/How it works|Help with Cutout|advanced-options/.test(html));assert(!/https?:\/\//.test(html));
 const script=await readFile(path.join(root,'studio.js'),'utf8');assert(!script.includes('/api/cutout'));
});
