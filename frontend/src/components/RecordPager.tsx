import {useState} from "react";
import {pageOf} from "../services/presentation";
export function useRecordPage<T>(records:readonly T[],size=20){
 const [selected,setSelected]=useState<number|null>(null);
 const page=pageOf(records,selected,size);
 return {...page,following:selected===null,select:setSelected};
}
export function RecordPager({page,pages,first,last,total,following,select,label}:{page:number;pages:number;first:number;last:number;total:number;following:boolean;select:(n:number|null)=>void;label:string}){
 return <nav className="record-pager" aria-label={label+" pagination"}>
   <p aria-live="polite">{first}–{last} of {total} · Page {page}/{pages}</p>
   <div><button type="button" className="secondary-button" disabled={page<=1} onClick={()=>select(page-1)}>Previous</button>
   <button type="button" className="secondary-button" disabled={page>=pages} onClick={()=>select(page+1)}>Next</button>
   <button type="button" className="secondary-button" disabled={following} onClick={()=>select(null)}>{following?"Following latest":"Latest"}</button></div>
 </nav>;
}
