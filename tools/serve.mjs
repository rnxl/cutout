import http from 'node:http';
import {readFile,stat} from 'node:fs/promises';
import path from 'node:path';
const root=path.resolve('dist');const port=Number(process.env.PORT||process.argv[2]||8765);
const rules=[];let current;
for(const line of (await readFile(path.join(root,'_headers'),'utf8')).split('\n')){
 if(!line.trim())continue;
 if(!line.startsWith(' ')){current={route:line.trim(),headers:[]};rules.push(current);}
 else{const at=line.indexOf(':');if(at>0)current.headers.push([line.slice(0,at).trim(),line.slice(at+1).trim()]);}
}
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.wasm':'application/wasm','.bin':'application/octet-stream','.json':'application/json','.woff2':'font/woff2','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png','.webp':'image/webp','.txt':'text/plain'};
http.createServer(async(req,res)=>{
 const pathname=new URL(req.url,'http://localhost').pathname;
 for(const rule of rules)if(rule.route.endsWith('*')?pathname.startsWith(rule.route.slice(0,-1)):pathname===rule.route)for(const [key,value] of rule.headers)res.setHeader(key,value);
 if(!['GET','HEAD'].includes(req.method)){res.writeHead(405);res.end();return;}
 let file;try{const route=decodeURIComponent(new URL(req.url,'http://localhost').pathname);file=path.resolve(root,'.'+(route==='/'?'/index.html':route));if(!file.startsWith(root+path.sep)||!(await stat(file)).isFile())throw Error();}catch{file=path.join(root,'404.html');res.statusCode=404;}
 try{const body=await readFile(file);res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');res.setHeader('Content-Length',body.length);res.end(req.method==='HEAD'?undefined:body);}catch{res.writeHead(500);res.end();}
}).listen(port,'127.0.0.1',()=>console.log(`Static Cutout: http://127.0.0.1:${port}/`));
