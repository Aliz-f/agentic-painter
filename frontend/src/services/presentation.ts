// Display-only title shortening. The original subject remains persisted and accessible.
export function shortTitle(subject:string,limit=68):string{
 const words=subject.trim().replace(/\s+/gu," ");
 const chars=Array.from(words);
 if(chars.length<=limit)return words;
 const prefix=chars.slice(0,limit-1).join("");
 const last=prefix.lastIndexOf(" ");
 return (last>=Math.floor(prefix.length*0.6)?prefix.slice(0,last):prefix).trimEnd()+"…";
}
// Page from the beginning with stable boundaries. New records do not move
// older pages. A null selection follows the newest page.
export function pageOf<T>(records:readonly T[],selected:number|null,size=20){
 const pages=Math.max(1,Math.ceil(records.length/size));
 const page=selected===null?pages:Math.min(pages,Math.max(1,selected));
 const offset=(page-1)*size;
 return {page,pages,rows:records.slice(offset,offset+size),first:records.length?offset+1:0,last:Math.min(records.length,offset+size),total:records.length};
}
