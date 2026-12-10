export function RichText({text}:{text:string}){
  const blocks=text.split(/\n\s*\n/);
  return <div className="rich-text">{blocks.map((block,index)=>{
    const lines=block.split('\n');
    if(lines.some(line=>line.trim().startsWith('|'))){
      const rows=lines.filter(l=>l.trim().startsWith('|')&&!/^\s*\|[\s:|\-]+\|\s*$/.test(l)).map(l=>l.trim().replace(/^\||\|$/g,'').split('|').map(c=>c.trim()));
      return <div className="table-wrap" key={index}><table><tbody>{rows.map((row,r)=><tr key={r}>{row.map((c,j)=>r===0?<th key={j}>{c}</th>:<td key={j}>{c}</td>)}</tr>)}</tbody></table></div>;
    }
    return <p key={index}>{block.replace(/^#{1,6} /gm,'').replace(/\*\*/g,'')}</p>;
  })}</div>;
}
