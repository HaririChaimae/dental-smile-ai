import {Appointment,timeLabel} from '@/lib/api';
export function CalendarGrid({appointments,day,period,onSelect}:{appointments:Appointment[];day:string;period:string;onSelect:(d:string)=>void}){
  if(period==='day')return null;
  const chosen=new Date(day+'T12:00:00Z');if(Number.isNaN(chosen.getTime()))return null;
  const first=new Date(chosen);if(period==='month')first.setUTCDate(1);
  first.setUTCDate(first.getUTCDate()-((first.getUTCDay()+6)%7));
  const count=period==='week'?7:42;
  return <div className="calendar-scroll"><div className="calendar-grid" role="group" aria-label={period==='week'?'Calendrier de la semaine':'Calendrier du mois'}>{['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi','Dimanche'].map(d=><div className="calendar-day-label" key={d}>{d}</div>)}{Array.from({length:count},(_,i)=>{const current=new Date(first);current.setUTCDate(current.getUTCDate()+i);const value=current.toISOString().slice(0,10);const items=appointments.filter(a=>a.status==='confirmed'&&a.start.slice(0,10)===value).sort((a,b)=>a.start.localeCompare(b.start));return <button key={value} className={'calendar-cell '+(value===day?'calendar-selected ':'')+(current.getUTCMonth()!==chosen.getUTCMonth()&&period==='month'?'outside-month':'')} aria-label={`${value}, ${items.length} rendez-vous`} onClick={()=>onSelect(value)}><span className="calendar-number">{current.getUTCDate()}</span>{items.slice(0,3).map(a=><span className="calendar-event" key={a.id}><strong>{timeLabel(a.start)}</strong> {a.name}</span>)}{items.length>3&&<small>+ {items.length-3} rendez-vous</small>}</button>;})}</div></div>;
}
