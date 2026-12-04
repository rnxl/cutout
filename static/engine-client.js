const workers=new Map();
let active=null;
let serial=0;
function clearWorkers(){for(const worker of workers.values())worker.terminate();workers.clear();}
function getWorker(key){
  if(workers.has(key))return workers.get(key);
  const worker=new Worker(new URL('./engine-worker.js',import.meta.url),{type:'module'});workers.set(key,worker);
  worker.onmessage=({data})=>{
    if(!active||data.id!==active.id||active.workerKey!==key)return;
    if(data.type==='progress'){active.onProgress?.(data.text);return;}
    if(data.type==='error'&&active.allowFallback&&data.retryBackend&&!active.tried.has(data.retryBackend)){
      active.tried.add(data.retryBackend);active.onProgress?.('Trying compatibility processing');
      if(data.retryBackend==='fast')clearWorkers();
      active.workerKey=data.retryBackend;
      getWorker(data.retryBackend).postMessage({id:active.id,file:active.file,backend:data.retryBackend});return;
    }
    const job=active;active=null;job.cleanup();
    if(data.type==='error')job.reject(new Error(data.message));
    else job.resolve({blob:data.blob,stats:{...data.stats,workerTotalMs:data.stats.totalMs,totalMs:performance.now()-job.started,retried:job.tried.size>1}});
  };
  worker.onerror=()=>{worker.terminate();workers.delete(key);if(active?.workerKey!==key)return;const job=active;active=null;job.cleanup();job.reject(new Error('Background removal could not run on this device. Try a smaller image.'));};
  return worker;
}
export function removeBackground(file,{signal,onProgress,backend='auto'}={}){
  if(active)return Promise.reject(new Error('Another image is still processing.'));
  if(signal?.aborted)return Promise.reject(signal.reason);
  return new Promise((resolve,reject)=>{
    const id=++serial;
    const abort=()=>{if(active?.id!==id)return;const job=active;active=null;clearWorkers();job.cleanup();reject(new DOMException('Processing cancelled','AbortError'));};
    active={id,file,started:performance.now(),workerKey:backend,allowFallback:backend==='auto',tried:new Set([backend]),resolve,reject,onProgress,cleanup:()=>signal?.removeEventListener('abort',abort)};
    signal?.addEventListener('abort',abort,{once:true});
    try{getWorker(backend).postMessage({id,file,backend});}catch(error){active=null;signal?.removeEventListener('abort',abort);reject(error);}
  });
}
