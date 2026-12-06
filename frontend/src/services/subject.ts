export function validSubject(subject:string):boolean{
  const points=Array.from(subject);
  return subject.trim().length>0&&points.length<=2000&&!points.some(ch=>ch.length===1&&ch.charCodeAt(0)>=0xd800&&ch.charCodeAt(0)<=0xdfff);
}
