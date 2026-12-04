const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
export function predictionMask(prediction,logits=false){
 const values=logits?new Float32Array(prediction.length):prediction;
 if(logits)for(let i=0;i<values.length;i++)values[i]=1/(1+Math.exp(-clamp(prediction[i],-80,80)));
 let low=Infinity,high=-Infinity;for(let i=0;i<values.length;i++){low=Math.min(low,values[i]);high=Math.max(high,values[i]);}
 const range=high-low,out=new Uint8Array(values.length);
 for(let i=0;i<out.length;i++)out[i]=Math.round(255*clamp(range>1e-6?(values[i]-low)/range:values[i],0,1));
 return out;
}
export function resizeMask(input,size,width,height){
 const out=new Uint8Array(width*height);
 for(let y=0;y<height;y++){
  const sy=clamp((y+.5)*size/height-.5,0,size-1),y0=Math.floor(sy),y1=Math.min(size-1,y0+1),fy=sy-y0;
  for(let x=0;x<width;x++){
   const sx=clamp((x+.5)*size/width-.5,0,size-1),x0=Math.floor(sx),x1=Math.min(size-1,x0+1),fx=sx-x0;
   out[y*width+x]=Math.round((input[y0*size+x0]*(1-fx)+input[y0*size+x1]*fx)*(1-fy)+(input[y1*size+x0]*(1-fx)+input[y1*size+x1]*fx)*fy);
  }
 }
 return out;
}
export function refineRGBA(rgba,mask,width,height){
 if(rgba.length!==width*height*4||mask.length!==width*height)throw Error('Image and mask dimensions differ');
 let opaque=true;for(let i=3;i<rgba.length;i+=4)if(rgba[i]!==255){opaque=false;break;}
 const output=new Uint8ClampedArray(rgba);
 const rx=clamp(Math.round(width/60),3,64),ry=clamp(Math.round(height/60),3,64);
 // The largest tile plus halo is 512x512. Eight exact integer integral
 // planes share one reusable allocation; no full-resolution float RGB copies.
 const integral=new Uint32Array(513*513*8);
 for(let ty=0;ty<height;ty+=384)for(let tx=0;tx<width;tx+=384){
  const ex=Math.min(width,tx+384),ey=Math.min(height,ty+384),left=Math.max(0,tx-rx),top=Math.max(0,ty-ry),right=Math.min(width,ex+rx),bottom=Math.min(height,ey+ry);
  const tw=right-left,th=bottom-top,stride=(tw+1)*8;
  let fg=false,bg=false;for(let y=top;y<bottom;y++)for(let x=left;x<right;x++){const a=mask[y*width+x];if(a>=240)fg=true;if(a<=15)bg=true;}
  if(!fg||!bg){for(let y=ty;y<ey;y++)for(let x=tx;x<ex;x++){const p=y*width+x,i=p*4;output[i+3]=opaque?mask[p]:Math.floor(rgba[i+3]*mask[p]/255);if(!output[i+3])output[i]=output[i+1]=output[i+2]=0;}continue;}
  integral.fill(0,0,stride);
  for(let y=0;y<th;y++){
   let fc=0,bc=0,fr=0,fgc=0,fb=0,br=0,bgc=0,bb=0;
   const row=(y+1)*stride;integral.fill(0,row,row+8);
   for(let x=0;x<tw;x++){
    const p=(y+top)*width+x+left,i=p*4,a=mask[p],f=a>=240?1:0,b=a<=15?1:0;
    const alpha=rgba[i+3]/255;
    const r=opaque?rgba[i]:Math.round(rgba[i]*alpha+127*(1-alpha)),g=opaque?rgba[i+1]:Math.round(rgba[i+1]*alpha+127*(1-alpha)),blue=opaque?rgba[i+2]:Math.round(rgba[i+2]*alpha+127*(1-alpha));
    fc+=f;bc+=b;fr+=r*f;fgc+=g*f;fb+=blue*f;br+=r*b;bgc+=g*b;bb+=blue*b;
    const at=row+(x+1)*8,up=at-stride;
    integral[at]=integral[up]+fc;integral[at+1]=integral[up+1]+bc;
    integral[at+2]=integral[up+2]+fr;integral[at+3]=integral[up+3]+fgc;integral[at+4]=integral[up+4]+fb;
    integral[at+5]=integral[up+5]+br;integral[at+6]=integral[up+6]+bgc;integral[at+7]=integral[up+7]+bb;
   }
  }
  for(let y=ty;y<ey;y++)for(let x=tx;x<ex;x++){
   const lx=Math.max(0,x-left-rx),ux=Math.min(tw,x-left+rx+1),ly=Math.max(0,y-top-ry),uy=Math.min(th,y-top+ry+1);
   const a=uy*stride+ux*8,b=ly*stride+ux*8,c=uy*stride+lx*8,d=ly*stride+lx*8;
   const sum=k=>integral[a+k]-integral[b+k]-integral[c+k]+integral[d+k];
   const fc=sum(0),bc=sum(1),fd=Math.max(1,fc),bd=Math.max(1,bc),p=y*width+x,i=p*4;
   const f0=sum(2)/fd,f1=sum(3)/fd,f2=sum(4)/fd,b0=sum(5)/bd,b1=sum(6)/bd,b2=sum(7)/bd;
   const d0=f0-b0,d1=f1-b1,d2=f2-b2,sourceA=rgba[i+3]/255;
   const r=opaque?rgba[i]:Math.round(rgba[i]*sourceA+127*(1-sourceA)),g=opaque?rgba[i+1]:Math.round(rgba[i+1]*sourceA+127*(1-sourceA)),blue=opaque?rgba[i+2]:Math.round(rgba[i+2]*sourceA+127*(1-sourceA));
   const s0=r-b0,s1=g-b1,s2=blue-b2,contrast=d0*d0+d1*d1+d2*d2;
   const alpha=clamp((s0*d0+s1*d1+s2*d2)/Math.max(1,contrast),0,1);
   const e0=s0-alpha*d0,e1=s1-alpha*d1,e2=s2-alpha*d2,mismatch=e0*e0+e1*e1+e2*e2;
   let weight=clamp(Math.min(fc,bc)/Math.max(3,.025*(uy-ly)*(ux-lx)),0,1);
   weight*=contrast/(contrast+750);weight/=1+mismatch/500;
   const matte=clamp(Math.round(mask[p]+weight*(255*alpha-mask[p])),0,255);
   output[i+3]=opaque?matte:Math.floor(rgba[i+3]*matte/255);
   if(opaque&&matte>2&&matte<250){const amount=clamp((weight-.4)/.6,0,1)*(1-matte/255);output[i]=Math.round(r+amount*d0);output[i+1]=Math.round(g+amount*d1);output[i+2]=Math.round(blue+amount*d2);}
   if(!output[i+3])output[i]=output[i+1]=output[i+2]=0;
  }
 }
 return output;
}

export function uncertainMask(mask){let partial=0;for(const alpha of mask)if(alpha>31&&alpha<224)partial++;return partial>mask.length*.35;}
