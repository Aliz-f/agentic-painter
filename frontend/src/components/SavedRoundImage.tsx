import { useCallback, useEffect, useState } from "react";
import { useRead } from "../hooks/useRead";
import type { SavedRound } from "../services/roundMappers";
import { roundService } from "../services/roundService";
import {blocksImage,imageIdentity} from "../services/integrationState";

function FetchedImage({ round,onVerified,blocked=false }: { round: SavedRound;onVerified?:(identity:string,valid:boolean)=>void;blocked?:boolean }) {
  // Immutable artifact identity, not a changing DTO object, drives image reads.
  const {runId,number,imageSha256,imageUrl}=round;
  const read = useCallback((signal: AbortSignal) => roundService.getImage(round,signal), [runId,number,imageSha256,imageUrl]);
  const { state, refresh } = useRead(`${round.runId}/${round.number}/${round.imageSha256}`, read);
  const [object, setObject] = useState<{blob: Blob; url: string} | null>(null);
  const [decodeFailed, setDecodeFailed] = useState(false);
  const [retrying,setRetrying]=useState(false);
  const blob = state.kind === "available" ? state.data : null;
  useEffect(() => {
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    setObject({blob,url});
    setDecodeFailed(false);
    return () => URL.revokeObjectURL(url);
  }, [blob]);
  const identity=imageIdentity(round);
  useEffect(()=>{if(state.kind==="error"){setRetrying(false);if(blocksImage(state.error))onVerified?.(identity,false);}},[state,identity,onVerified]);
  const ready = blob !== null && object?.blob === blob && !decodeFailed && (!blocked||retrying);
  return <div className="canvas-viewport">
    {ready ? <img className="saved-round-image" src={object.url} alt={`Original saved painting, round ${round.number}`} width={200} height={200}
      onError={() => {setDecodeFailed(true);setRetrying(false);onVerified?.(identity,false);}} onLoad={event => {
        if(blocked&&!retrying)return;
        if (event.currentTarget.naturalWidth !== 200 || event.currentTarget.naturalHeight !== 200) {setDecodeFailed(true);setRetrying(false);onVerified?.(identity,false);}
        else {onVerified?.(identity,true);setRetrying(false);}
      }}/> :
      <div className="canvas-placeholder">
        {state.kind === "error" || decodeFailed || (blocked&&!retrying) ? <>
          <h3>Image unavailable</h3><p role="alert">{decodeFailed ? "The saved PNG could not be decoded." : state.kind === "error" ? state.error.message : "Image verification failed in another view. Retry original bytes."}</p>
          <button type="button" className="secondary-button" onClick={() => {setDecodeFailed(false); setRetrying(true); void refresh();}}>Retry image</button>
        </> : <p role="status">Loading original saved PNG…</p>}
      </div>}
  </div>;
}
export function SavedRoundImage({ round,onVerified,blocked=false }: { round: SavedRound | null;onVerified?:(identity:string,valid:boolean)=>void;blocked?:boolean }) {
  if (round?.imageUrl && round.status !== "error") return <FetchedImage key={`${round.runId}/${round.number}/${round.imageSha256}`} round={round} onVerified={onVerified} blocked={blocked}/>;
  return <div className="canvas-viewport"><div className="canvas-placeholder">
    <h3>{round?.status === "error" ? "Artifact unavailable" : round?.status === "incomplete" ? "No saved image" : "Awaiting saved snapshot"}</h3>
    <p>{round?.status === "error" ? "The backend flagged this round's evidence as invalid." :
      round?.status === "incomplete" ? "Execution ended before an image was committed." : "Only original committed PNGs are displayed."}</p>
  </div></div>;
}
