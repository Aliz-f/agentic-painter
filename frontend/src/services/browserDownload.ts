import type {DownloadArtifact} from "./artifactService.ts";
export interface DownloadHost {
  createUrl:(blob:Blob)=>string;
  revokeUrl:(url:string)=>void;
  activate:(url:string,filename:string)=>void;
  later:(fn:()=>void)=>void;
}
const browserHost:DownloadHost={
  createUrl:blob=>URL.createObjectURL(blob),
  revokeUrl:url=>URL.revokeObjectURL(url),
  activate:(url,filename)=>{
    const anchor=document.createElement("a");
    anchor.href=url;anchor.download=filename;anchor.style.display="none";
    document.body.appendChild(anchor);
    try{anchor.click();}finally{anchor.remove();}
  },
  // Give the browser time to consume the Blob URL, then release it.
  later:fn=>{setTimeout(fn,30000);},
};
export function initiateDownload(artifact:DownloadArtifact,host:DownloadHost=browserHost){
  const url=host.createUrl(artifact.blob);
  try{host.activate(url,artifact.filename);host.later(()=>host.revokeUrl(url));}
  catch(error){host.revokeUrl(url);throw error;}
}
