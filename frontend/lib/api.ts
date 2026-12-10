export type Service={id:number;name:string;price:string;duration:number;dentists:string;active:boolean};
export type Dentist={id:number;name:string;specialty:string;days:string;active:boolean};
export type Slot={start:string;dentist_id:number;dentist:string;duration:number};
export type Appointment={id:string;name:string;phone:string;service_id:number;service:string;dentist_id:number;dentist:string;start:string;end:string;status:string;new_patient:boolean;reminder_consent:boolean};
export type Message={role:'user'|'assistant';text:string;stage?:string;language?:string;slots?:Slot[];services?:Service[];summary?:Slot&{service:string;price:string;name:string;phone:string;new_patient:boolean};appointment?:Appointment;sources?:{id:string;title:string;version:number}[]};
export type Action={type?:string;language?:string;service_id?:number;dentist_id?:number;start?:string;value?:boolean;reminder_consent?:boolean};
export type Hours={weekday:number;opens:number;closes:number;pause_start:number;pause_end:number;closed:boolean};
export type Clinic={services:Service[];dentists:Dentist[];hours:Hours[];demo:boolean;name:string;knowledge_version:number;today:string};
let serverDay='';
export async function api<T=Record<string,unknown>>(path:string,options:RequestInit={}):Promise<T>{
  const response=await fetch('/api'+path,{...options,headers:{'Content-Type':'application/json',...options.headers},credentials:'same-origin',cache:'no-store'});
  const result=await response.json();
  if(!response.ok){const detail=result.detail;throw new Error(typeof detail==='string'?detail:Array.isArray(detail)?'Vérifiez les informations saisies.':'Le service est momentanément indisponible.');}
  if(typeof result.today==='string')serverDay=result.today;
  return result as T;
}
export function post<T=Record<string,unknown>>(path:string,data:unknown,method='POST'){return api<T>(path,{method,body:JSON.stringify(data)});}
// API timestamps are already normalized to Africa/Casablanca with an explicit offset.
// Keep those wall-clock parts: browser ICU timezone databases can differ from Python tzdata.
export function dateLabel(value:string){return new Intl.DateTimeFormat('fr-MA',{dateStyle:'full',timeZone:'UTC'}).format(new Date(value.slice(0,10)+'T12:00:00Z'));}
export function timeLabel(value:string){return value.slice(11,16);}
export function today(){return serverDay||new Intl.DateTimeFormat('en-CA',{timeZone:'Africa/Casablanca',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());}
export function minutesLabel(value:number){return `${Math.floor(value/60).toString().padStart(2,'0')}:${(value%60).toString().padStart(2,'0')}`;}
