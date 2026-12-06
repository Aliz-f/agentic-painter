// A burst during a pending read schedules one trailing batch. A reset
// invalidates in-flight results even if an injected transport ignores abort.
export function createReconciler<T>(read:(signal:AbortSignal)=>Promise<T>,publish:(value:T)=>void,fail:(error:unknown)=>void,busy:(value:boolean)=>void){
  let stopped=false,dirty=false,running:Promise<void>|null=null;
  let generation=0,controller:AbortController|null=null;
  const drain=async()=>{
    if(stopped)return;
    busy(true);
    try{
      while(dirty&&!stopped){
        dirty=false;
        const batch=new AbortController(),epoch=generation;controller=batch;
        try{const value=await read(batch.signal);if(!stopped&&epoch===generation)publish(value);}
        catch(error){if(!stopped&&epoch===generation)fail(error);}
        finally{if(controller===batch)controller=null;}
      }
    }finally{if(!stopped)busy(false);running=null;}
  };
  return {
    request(){if(stopped)return Promise.resolve();dirty=true;if(!running)running=Promise.resolve().then(drain);return running;},
    reset(){if(stopped)return;generation++;controller?.abort();},
    stop(){stopped=true;dirty=false;generation++;controller?.abort();},
  };
}
