import test from 'node:test';
import assert from 'node:assert/strict';
import {reconcileRGBA} from './reconcile.js';
function scene(hole=false){const w=128,h=128,source=new Uint8ClampedArray(w*h*4),fast=new Uint8ClampedArray(w*h*4),detail=new Uint8ClampedArray(w*h*4);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,inside=x>=40&&x<100&&y>=20&&y<100,extra=x>=30&&x<40&&y>=45&&y<65,isHole=hole&&x>=60&&x<70&&y>=50&&y<60;source.set(inside||extra?[230,30,20,255]:[20,30,230,255],i);fast.set([230,30,20,inside||extra?255:0],i);detail.set([230,30,20,inside&&!isHole?255:0],i);}return{w,h,source,fast,detail};}
test('color-supported adjoining missing subject regions can be recovered',()=>{const s=scene(),r=reconcileRGBA(s.source,s.fast,s.detail,s.w,s.h);assert.equal(r.restored,1);assert.equal(r.rgba[(55*s.w+35)*4+3],255);});
test('enclosed background holes remain transparent',()=>{const s=scene(true),r=reconcileRGBA(s.source,s.fast,s.detail,s.w,s.h);assert.equal(r.rgba[(55*s.w+65)*4+3],0);});
