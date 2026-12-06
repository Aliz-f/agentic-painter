// A burst during a pending read schedules one trailing batch.
export function createReconciler<T>(read:(signal:AbortSignal)=>Promise<T>,publish:(value:T)=>void,fail:(error:unknown)=>void,busy:(value:boolean)=>void){
  let stopped=false,dirty=false,running:Promise<void>|null=null;
  const controller=new AbortController();
  const drain=async()=>{if(stopped)return;busy(true);try{while(dirty&&!stopped){dirty=false;try{const value=await read(controller.signal);if(!stopped)publish(value);}catch(error){if(!stopped)fail(error);}}}finally{if(!stopped)busy(false);running=null;}};
  return {request(){if(stopped)return Promise.resolve();dirty=true;if(!running)running=Promise.resolve().then(drain);return running;},stop(){stopped=true;dirty=false;controller.abort();}};
}
