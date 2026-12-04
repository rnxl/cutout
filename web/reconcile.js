// Conservative agreement check from the Python engine: restore a substantial
// connected piece only when both silhouettes and adjacent foreground colors agree.
function morphology(input,w,h,radius,erode=false){
 const temp=new Uint8Array(w*h),out=new Uint8Array(w*h);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  let v=erode?1:0;for(let k=-radius;k<=radius;k++){const n=x+k,s=n>=0&&n<w?input[y*w+n]:0;v=erode?(v&&s):(v||s);}temp[y*w+x]=v?1:0;
 }
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  let v=erode?1:0;for(let k=-radius;k<=radius;k++){const n=y+k,s=n>=0&&n<h?temp[n*w+x]:0;v=erode?(v&&s):(v||s);}out[y*w+x]=v?1:0;
 }
 return out;
}
function paletteDistance(samples,palette){
 const distances=[];const count=Math.min(128,samples.length);
 for(let i=0;i<count;i++){
  const s=samples[Math.round(i*(samples.length-1)/Math.max(1,count-1))];let a=Infinity,b=Infinity,c=Infinity;
  const size=Math.min(512,palette.length);
  for(let j=0;j<size;j++){
   const p=palette[Math.round(j*(palette.length-1)/Math.max(1,size-1))],d=(s[0]-p[0])**2+(s[1]-p[1])**2+(s[2]-p[2])**2;
   if(d<a){c=b;b=a;a=d;}else if(d<b){c=b;b=d;}else if(d<c)c=d;
  }
  distances.push((a+b+c)/3);
 }
 return distances;
}
export function reconcileRGBA(source,compact,detail,width,height){
 const scale=Math.min(1,256/Math.max(width,height)),w=Math.max(1,Math.round(width*scale)),h=Math.max(1,Math.round(height*scale)),n=w*h;
 const f=new Uint8Array(n),d=new Uint8Array(n),colors=new Uint8Array(n*3);let intersection=0,union=0;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const px=Math.min(width-1,Math.floor((x+.5)*width/w)),py=Math.min(height-1,Math.floor((y+.5)*height/h)),p=py*width+px,i=y*w+x;
  f[i]=compact[p*4+3];d[i]=detail[p*4+3];
  for(let c=0;c<3;c++)colors[i*3+c]=source[p*4+c];
  if(f[i]>=128&&d[i]>=128)intersection++;if(f[i]>=128||d[i]>=128)union++;
 }
 if(intersection/Math.max(1,union)<.86)return{rgba:detail,restored:0};
 const exterior=new Uint8Array(n),queue=new Int32Array(n);let head=0,tail=0;
 function add(i){if(d[i]<128&&!exterior[i]){exterior[i]=1;queue[tail++]=i;}}
 for(let x=0;x<w;x++){add(x);add((h-1)*w+x);}for(let y=0;y<h;y++){add(y*w);add(y*w+w-1);}
 while(head<tail){const i=queue[head++],x=i%w;if(x)add(i-1);if(x<w-1)add(i+1);if(i>=w)add(i-w);if(i<n-w)add(i+w);}
 const missing=new Uint8Array(n),commonFg=new Uint8Array(n),commonBg=new Uint8Array(n);
 for(let i=0;i<n;i++){missing[i]=exterior[i]&&f[i]>=204&&d[i]<=64?1:0;commonFg[i]=f[i]>=245&&d[i]>=245?1:0;commonBg[i]=f[i]<=10&&d[i]<=10?1:0;}
 const thick=morphology(missing,w,h,2,true),pending=missing.slice(),accepted=new Uint8Array(n);let restored=0;
 const color=i=>[colors[i*3],colors[i*3+1],colors[i*3+2]];
 for(let seed=0;seed<n;seed++){
  if(!pending[seed])continue;
  head=0;tail=1;queue[0]=seed;pending[seed]=0;const region=new Uint8Array(n);let thickCount=0;
  while(head<tail){const i=queue[head++],x=i%w;region[i]=1;thickCount+=thick[i];
   for(const j of [x?i-1:-1,x<w-1?i+1:-1,i>=w?i-w:-1,i<n-w?i+w:-1])if(j>=0&&pending[j]){pending[j]=0;queue[tail++]=j;}
  }
  if(tail<Math.max(24,.0015*n)||thickCount<4)continue;
  const ring=morphology(region,w,h,8),fg=[],bg=[],samples=[];
  for(let i=0;i<n;i++){if(ring[i]&&commonFg[i])fg.push(color(i));if(ring[i]&&commonBg[i])bg.push(color(i));if(region[i]&&thick[i])samples.push(color(i));}
  if(fg.length<12)continue;
  if(bg.length<12){bg.length=0;for(let i=0;i<n;i++)if(commonBg[i])bg.push(color(i));}
  if(bg.length<3)continue;
  const fd=paletteDistance(samples,fg),bd=paletteDistance(samples,bg);let votes=0;
  for(let i=0;i<fd.length;i++)if(fd[i]<.8*bd[i])votes++;
  if(votes/Math.max(1,fd.length)<.65)continue;
  for(let i=0;i<n;i++)if(region[i])accepted[i]=1;restored++;
 }
 if(!restored)return{rgba:detail,restored:0};
 const selection=morphology(accepted,w,h,3),out=detail.slice();
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
  const sx=Math.max(0,Math.min(w-1,(x+.5)*w/width-.5)),sy=Math.max(0,Math.min(h-1,(y+.5)*h/height-.5)),x0=Math.floor(sx),y0=Math.floor(sy),fx=sx-x0,fy=sy-y0,x1=Math.min(w-1,x0+1),y1=Math.min(h-1,y0+1);
  const support=(selection[y0*w+x0]*(1-fx)+selection[y0*w+x1]*fx)*(1-fy)+(selection[y1*w+x0]*(1-fx)+selection[y1*w+x1]*fx)*fy;
  if(!support)continue;
  const p=(y*width+x)*4,previous=detail[p+3],alpha=Math.round(previous+(Math.max(previous,compact[p+3])-previous)*support),delta=alpha-previous;
  if(!delta)continue;
  const weight=Math.floor((255*delta+Math.floor(alpha/2))/Math.max(1,alpha));out[p+3]=alpha;
  for(let c=0;c<3;c++)out[p+c]=Math.round((compact[p+c]*weight+detail[p+c]*(255-weight))/255);
 }
 return{rgba:out,restored};
}
