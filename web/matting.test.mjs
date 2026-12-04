import test from 'node:test';
import assert from 'node:assert/strict';
import {resizeMask,refineRGBA,predictionMask,uncertainMask} from './matting.js';

test('low-contrast semantic logits preserve foreground and background endpoints',()=>{
 assert.deepEqual([...predictionMask(new Float32Array([-.01,0,.01]),true)],[0,127,255]);
 const mask=predictionMask(new Float32Array([.2,.4,.6]));
 assert.equal(mask[0],0);assert.equal(mask[2],255);assert(Math.abs(mask[1]-127.5)<=.5);
});

test('transparent source pixels remain invisible and carry no hidden color',()=>{
 const source=new Uint8ClampedArray([200,50,90,0,80,60,40,0]);
 assert.deepEqual([...refineRGBA(source,new Uint8Array([255,255]),2,1)],[0,0,0,0,0,0,0,0]);
});
test('segmentation cannot increase existing source opacity',()=>{
 const source=new Uint8ClampedArray([200,50,90,80,80,60,40,160]);
 const out=refineRGBA(source,new Uint8Array([200,255]),2,1);
 assert(out[3]<=80);assert(out[7]<=160);assert.equal(out[7],160);
 assert.deepEqual([...out.slice(4,7)],[80,60,40]);
});
test('confident uniform foreground retains its original visible colors',()=>{
 const source=new Uint8ClampedArray([200,50,90,255,80,60,40,255]);
 assert.deepEqual(refineRGBA(source,new Uint8Array([255,255]),2,1),source);
});
test('matting preserves an unambiguous color boundary across tile edges',()=>{
 const w=770,h=5,source=new Uint8ClampedArray(w*h*4),mask=new Uint8Array(w*h);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){const p=y*w+x,i=p*4;source[i]=x<385?250:5;source[i+1]=x<385?180:20;source[i+2]=x<385?20:150;source[i+3]=255;mask[p]=x<385?255:0;}
 const out=refineRGBA(source,mask,w,h);
 for(let p=0;p<w*h;p++)assert.equal(out[p*4+3],mask[p]);
 assert.deepEqual([...out.slice(384*4,384*4+4)],[250,180,20,255]);
 assert.deepEqual([...out.slice(385*4,385*4+4)],[0,0,0,0]);
});
test('mask interpolation holds corners and produces smooth fractional opacity',()=>{
 assert.deepEqual([...resizeMask(new Uint8Array([0,255,0,255]),2,2,2)],[0,255,0,255]);
 assert.deepEqual([...resizeMask(new Uint8Array([0,255,0,255]),2,3,1)],[0,128,255]);
});

test('an uncertain frame-wide soft mask requests a compatibility retry',()=>{
 assert(uncertainMask(new Uint8Array([90,120,130,170])));
 assert(!uncertainMask(new Uint8Array([0,0,0,255,255,128])));
});
