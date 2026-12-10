import asyncio
import json
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date, timedelta, timezone
from typing import Literal
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func, or_, delete
from sqlalchemy.exc import IntegrityError
from .config import DEMO, ORIGINS
from .db import (transaction, now, PatientSession, Appointment, Verification, Dentist, Service,
                 Knowledge, Closure, Handoff, Notification, Audit, OpeningHour)
from .seed import initialize
from .security import session, staff, admin, login, limit, digest, check_verified
from .scheduling import (get_available_slots, create_appointment, reschedule_appointment,
                         cancel_appointment, serialize, phone_number, parse_start, local, iso, lock_dentist)
from .tools import get_clinic_information, notify_receptionist, find_appointment
from .agent import run_agent, TEXT
from .notifications import enqueue, deliver_due

async def worker():
    while True:
        try: await asyncio.to_thread(deliver_due)
        except Exception:
            # No sensitive payload is logged. Pending work remains in the durable outbox.
            import logging
            logging.getLogger('dental').error('Notification worker unavailable; retry in 30 seconds')
        await asyncio.sleep(30)

@asynccontextmanager
async def lifespan(app):
    initialize()
    task=asyncio.create_task(worker())
    yield
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass

app=FastAPI(title='Dental Smile Reception',version='1.0.0',lifespan=lifespan,docs_url='/docs' if DEMO else None,redoc_url=None)

@app.middleware('http')
async def protect(request:Request, call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        if origin and origin not in ORIGINS: return JSONResponse({'detail':'Origine non autorisée.'},status_code=403)
        if request.headers.get('sec-fetch-site')=='cross-site': return JSONResponse({'detail':'Requête intersite refusée.'},status_code=403)
        if not request.headers.get('content-type','').startswith('application/json'):
            return JSONResponse({'detail':'Content-Type application/json requis.'},status_code=415)
        length=request.headers.get('content-length','0')
        if not length.isdigit() or int(length)>150000: return JSONResponse({'detail':'Requête trop volumineuse.'},status_code=413)
    try:
        limit('ip:'+str(request.client.host if request.client else 'unknown'),180)
    except HTTPException as exc: return JSONResponse({'detail':exc.detail},status_code=exc.status_code)
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response

@app.exception_handler(IntegrityError)
async def conflict(request,exc): return JSONResponse({'detail':'Conflit de réservation ou de configuration. Actualisez puis réessayez.'},status_code=409)

class StrictModel(BaseModel): model_config=ConfigDict(extra='forbid')
class Action(StrictModel):
    type: Literal['book','reset','handoff','manage','service','slot','confirm','answer','language'] | None=None
    language: Literal['fr','ar','dar'] | None=None
    service_id: int | None=None
    dentist_id: int | None=None
    start: str | None=Field(default=None,max_length=50)
    value: bool | None=None
    reminder_consent: bool=False

class ChatInput(StrictModel):
    message: str=Field(default='',max_length=2000)
    action: Action=Field(default_factory=Action)

class BookingInput(StrictModel):
    name: str=Field(min_length=3,max_length=120)
    phone: str=Field(min_length=9,max_length=25)
    service_id: int=Field(gt=0)
    dentist_id: int=Field(gt=0)
    start: str=Field(max_length=50)
    confirmed: bool=False
    new_patient: bool=True
    reminder_consent: bool=False

class MoveInput(StrictModel):
    dentist_id: int=Field(gt=0)
    start: str=Field(max_length=50)
    confirmed: bool=False

class LoginInput(StrictModel):
    username:str=Field(max_length=50)
    password:str=Field(max_length=200)

class VerifyRequest(StrictModel):
    reference:str=Field(min_length=3,max_length=32)
    phone:str=Field(min_length=9,max_length=25)

class VerifyInput(StrictModel):
    challenge_id:str=Field(max_length=64)
    code:str=Field(pattern=r'^\d{6}$')

class HandoffInput(StrictModel):
    message:str=Field(min_length=3,max_length=2000)
    contact:str=Field(default='',max_length=100)

@app.get('/api/health')
def health(): return {'status':'ok','demo':DEMO,'timezone':'Africa/Casablanca'}

@app.get('/api/clinic')
def clinic():
    with transaction() as db: return {**get_clinic_information(db),'demo':DEMO}

@app.get('/api/session')
def current_session(request:Request,response:Response):
    current=session(request,response)
    memory=json.loads(current.state)
    return {'role':current.role,'demo':DEMO,'language':memory.get('lang','fr'),'history':memory.get('history',[]),'stage':memory.get('stage','idle')}

@app.post('/api/chat')
def chat(payload:ChatInput,request:Request,response:Response):
    current=session(request,response)
    limit('chat:'+current.id,40)
    with transaction() as db:
        row=db.scalar(select(PatientSession).where(PatientSession.id==current.id).with_for_update())
        memory=json.loads(row.state)
        reply,memory=run_agent(db,row.id,payload.message,payload.action.model_dump(exclude_none=True),memory)
        history=memory.get('history',[])
        if payload.message: history.append({'role':'user','text':payload.message})
        history.append({'role':'assistant',**reply})
        memory['history']=history[-30:]
        row.state=json.dumps(memory,ensure_ascii=False)
        return {**reply,'demo':DEMO}

@app.get('/api/slots')
def slots(service_id:int,day:date,dentist_id:int|None=None):
    with transaction() as db: return {'slots':get_available_slots(db,service_id,day,dentist_id)}

@app.post('/api/appointments',status_code=201)
def book(payload:BookingInput,request:Request,response:Response):
    current=session(request,response)
    limit('book:'+current.id,10,3600)
    with transaction() as db: return create_appointment(db,current.id,payload.model_dump())

@app.post('/api/verification/request')
def request_verification(payload:VerifyRequest,request:Request,response:Response):
    current=session(request,response)
    limit('verify:'+current.id,5,600)
    phone=phone_number(payload.phone)
    limit('verify-phone:'+phone,5,600)
    ref=payload.reference.strip().upper()
    challenge=secrets.token_urlsafe(24); code=str(secrets.randbelow(1000000)).zfill(6)
    valid=False
    with transaction() as db:
        a=db.get(Appointment,ref)
        valid=bool(a and secrets.compare_digest(a.phone,phone))
        # Both valid and invalid references get indistinguishable challenges.
        db.add(Verification(id=challenge,owner=current.id,appointment_id=ref if valid else '',code_hash=digest(challenge+code),expires=now()+timedelta(minutes=5)))
        if valid: enqueue(db,phone,f'Dental Smile : code de vérification {code}, valable 5 minutes. Ne le partagez pas.')
    result={'challenge_id':challenge,'message':'Si les informations correspondent, un code est envoyé au numéro enregistré.'}
    if DEMO: result['demo_code']=code # Intentionally simulated; forbidden in non-demo mode.
    return result

@app.post('/api/verification/confirm')
def confirm_verification(payload:VerifyInput,request:Request,response:Response):
    current=session(request,response)
    limit('verify-confirm:'+current.id,15,600)
    success=False; ref=''
    with transaction() as db:
        challenge=db.scalar(select(Verification).where(Verification.id==payload.challenge_id).with_for_update())
        if challenge and challenge.owner==current.id and challenge.expires>now() and not challenge.used and challenge.attempts<5:
            challenge.attempts+=1
            if challenge.appointment_id and secrets.compare_digest(challenge.code_hash,digest(payload.challenge_id+payload.code)):
                challenge.used=True; ref=challenge.appointment_id; success=True
                row=db.scalar(select(PatientSession).where(PatientSession.id==current.id).with_for_update())
                memory=json.loads(row.state); verified=memory.setdefault('verified',{})
                verified[ref]=(now()+timedelta(minutes=15)).replace(tzinfo=timezone.utc).timestamp(); row.state=json.dumps(memory,ensure_ascii=False)
                db.add(Audit(actor=current.id,action='identity.verify',resource=ref))
    if not success: raise HTTPException(403,'Code incorrect, expiré ou informations non reconnues.')
    return {'verified':True,'reference':ref}

@app.get('/api/appointments/{ref}')
def get_appointment(ref:str,request:Request,response:Response):
    current=session(request,response)
    with transaction() as db: return serialize(db,find_appointment(db,current.id,ref))

@app.patch('/api/appointments/{ref}')
def move_appointment(ref:str,payload:MoveInput,request:Request,response:Response):
    current=session(request,response)
    with transaction() as db: return reschedule_appointment(db,current.id,find_appointment(db,current.id,ref),payload.model_dump())

@app.post('/api/appointments/{ref}/cancel')
def remove_appointment(ref:str,payload:dict,request:Request,response:Response):
    if payload.get('confirmed') is not True: raise HTTPException(422,'Confirmation explicite requise.')
    current=session(request,response)
    with transaction() as db: return cancel_appointment(db,current.id,find_appointment(db,current.id,ref))

@app.post('/api/handoffs')
def handoff(payload:HandoffInput,request:Request,response:Response):
    current=session(request,response)
    limit('handoff:'+current.id,5,3600)
    with transaction() as db: return {'id':notify_receptionist(db,current.id,payload.message,payload.contact),'status':'open'}

@app.post('/api/auth/login')
def auth_login(payload:LoginInput,request:Request,response:Response):
    limit('login:'+str(request.client.host),8,900)
    return login(request,response,payload.username,payload.password)

@app.post('/api/auth/logout')
def logout(request:Request,response:Response):
    with transaction() as db:
        row=db.get(PatientSession,digest(request.cookies.get('dental_session','')))
        if row: row.expires=now()
    response.delete_cookie('dental_session',path='/')
    return {'ok':True}

@app.get('/api/admin/overview')
def overview(request:Request):
    current=staff(request)
    with transaction() as db:
        appointments=[serialize(db,a) for a in db.scalars(select(Appointment).order_by(Appointment.start.desc()).limit(1000))]
        handoffs=[{'id':h.id,'message':h.message,'contact':h.contact,'status':h.status,'created':iso(h.created)} for h in db.scalars(select(Handoff).order_by(Handoff.created.desc()).limit(100))]
        notifications=[{'id':n.id,'channel':n.channel,'status':n.status,'attempts':n.attempts,'due':iso(n.due),'appointment_id':n.appointment_id} for n in db.scalars(select(Notification).order_by(Notification.id.desc()).limit(100))]
        closures=[{'id':c.id,'dentist_id':c.dentist_id,'start':iso(c.start),'end':iso(c.end),'reason':c.reason} for c in db.scalars(select(Closure).order_by(Closure.start))]
        return {'role':current.role,'appointments':appointments,'handoffs':handoffs,'notifications':notifications,'closures':closures,'today':local(now()).date().isoformat(),'clinic':get_clinic_information(db)}

@app.patch('/api/admin/appointments/{ref}')
def staff_move(ref:str,payload:MoveInput,request:Request):
    current=staff(request)
    with transaction() as db:
        a=db.get(Appointment,ref)
        if not a: raise HTTPException(404,'Rendez-vous introuvable.')
        return reschedule_appointment(db,current.id,a,payload.model_dump())

@app.post('/api/admin/appointments/{ref}/cancel')
def staff_cancel(ref:str,payload:dict,request:Request):
    current=staff(request)
    if payload.get('confirmed') is not True: raise HTTPException(422,'Confirmation requise.')
    with transaction() as db:
        a=db.get(Appointment,ref)
        if not a: raise HTTPException(404,'Rendez-vous introuvable.')
        return cancel_appointment(db,current.id,a)

class StatusInput(StrictModel): status:Literal['open','closed']

class PatientInput(StrictModel):
    original_phone:str=Field(min_length=9,max_length=25)
    name:str=Field(min_length=3,max_length=120)
    phone:str=Field(min_length=9,max_length=25)

@app.patch('/api/admin/patients')
def update_patient(payload:PatientInput,request:Request):
    current=staff(request)
    original,new=phone_number(payload.original_phone),phone_number(payload.phone)
    with transaction() as db:
        items=list(db.scalars(select(Appointment).where(Appointment.phone==original).with_for_update()))
        if not items: raise HTTPException(404,'Patient introuvable.')
        if new!=original and db.scalar(select(Appointment.id).where(Appointment.phone==new).limit(1)):
            raise HTTPException(409,'Ce numéro est déjà associé à un autre dossier. Vérifiez avec le patient.')
        for a in items:
            a.name=payload.name.strip(); a.phone=new
            for n in db.scalars(select(Notification).where(Notification.appointment_id==a.id,Notification.status=='pending')): n.recipient=new
        db.add(Audit(actor=current.id,action='patient.update',resource=items[0].id))
    return {'ok':True}

@app.patch('/api/admin/handoffs/{item_id}')
def update_handoff(item_id:int,payload:StatusInput,request:Request):
    current=staff(request)
    with transaction() as db:
        item=db.get(Handoff,item_id)
        if not item: raise HTTPException(404,'Demande introuvable.')
        item.status=payload.status; db.add(Audit(actor=current.id,action='handoff.'+payload.status,resource=str(item_id)))
    return {'ok':True}

@app.get('/api/admin/knowledge')
def get_knowledge(request:Request):
    admin(request)
    with transaction() as db:
        document=db.get(Knowledge,1); return {'content':document.content,'version':document.version}

class KnowledgeInput(StrictModel):
    content:str=Field(min_length=100,max_length=100000)
    version:int=Field(gt=0)
    validated:bool=False

@app.put('/api/admin/knowledge')
def save_knowledge(payload:KnowledgeInput,request:Request):
    current=admin(request)
    if not payload.validated: raise HTTPException(422,'Validation du cabinet requise.')
    with transaction() as db:
        document=db.scalar(select(Knowledge).where(Knowledge.id==1).with_for_update())
        if document.version!=payload.version: raise HTTPException(409,'Document modifié par un autre utilisateur. Rechargez-le.')
        document.content=payload.content; document.version+=1
        db.add(Audit(actor=current.id,action='knowledge.publish',resource=str(document.version)))
        return {'version':document.version,'content':document.content}

class ServiceInput(StrictModel):
    name:str=Field(min_length=3,max_length=120)
    price:str=Field(min_length=1,max_length=100)
    duration:int=Field(ge=0,le=240)
    dentists:str=Field(pattern=r'^\d+(,\d+)*$')
    active:bool=True

@app.put('/api/admin/services/{item_id}')
def save_service(item_id:int,payload:ServiceInput,request:Request):
    current=admin(request)
    with transaction() as db:
        if any(not db.get(Dentist,int(d)) for d in payload.dentists.split(',')): raise HTTPException(422,'Praticien inconnu.')
        item=db.get(Service,item_id) if item_id else None
        if not item: item=Service(**payload.model_dump()); db.add(item)
        else:
            for k,v in payload.model_dump().items(): setattr(item,k,v)
        db.flush(); db.add(Audit(actor=current.id,action='service.save',resource=str(item.id)))
        return {'id':item.id}

class DentistInput(StrictModel):
    name:str=Field(min_length=3,max_length=100)
    specialty:str=Field(min_length=3,max_length=200)
    days:str=Field(pattern=r'^[0-5](,[0-5])*$')
    active:bool=True

@app.put('/api/admin/dentists/{item_id}')
def save_dentist(item_id:int,payload:DentistInput,request:Request):
    current=admin(request)
    with transaction() as db:
        item=lock_dentist(db,item_id) if item_id else None
        if not item: item=Dentist(**payload.model_dump()); db.add(item)
        else:
            for k,v in payload.model_dump().items(): setattr(item,k,v)
        db.flush(); db.add(Audit(actor=current.id,action='dentist.save',resource=str(item.id)))
        return {'id':item.id}

class ClosureInput(StrictModel):
    dentist_id:int|None=None
    start:str=Field(max_length=50)
    end:str=Field(max_length=50)
    reason:str=Field(min_length=3,max_length=200)

@app.post('/api/admin/closures')
def add_closure(payload:ClosureInput,request:Request):
    current=admin(request)
    start,end=parse_start(payload.start),parse_start(payload.end)
    if end<=start: raise HTTPException(422,'La fin doit suivre le début.')
    with transaction() as db:
        dentists=list(db.scalars(select(Dentist).order_by(Dentist.id).with_for_update()))
        if payload.dentist_id and not any(d.id==payload.dentist_id for d in dentists): raise HTTPException(422,'Praticien inconnu.')
        query=select(Appointment.id).where(Appointment.status=='confirmed',Appointment.start<end,Appointment.end>start)
        if payload.dentist_id: query=query.where(Appointment.dentist_id==payload.dentist_id)
        if db.scalar(query.limit(1)): raise HTTPException(409,'Des rendez-vous existent sur cette période. Déplacez-les avant de fermer le créneau.')
        item=Closure(**{**payload.model_dump(),'start':start,'end':end}); db.add(item); db.flush()
        db.add(Audit(actor=current.id,action='closure.create',resource=str(item.id)))
        return {'id':item.id}

@app.delete('/api/admin/closures/{item_id}')
def delete_closure(item_id:int,request:Request):
    current=admin(request)
    with transaction() as db:
        item=db.get(Closure,item_id)
        if not item: raise HTTPException(404,'Fermeture introuvable.')
        db.delete(item); db.add(Audit(actor=current.id,action='closure.delete',resource=str(item_id)))
    return {'ok':True}

@app.get('/api/admin/settings')
def settings(request:Request):
    admin(request)
    import os
    return {'demo':DEMO,'rag_mode':os.getenv('RAG_MODE','lexical'),'llm_model':os.getenv('LLM_MODEL','openai/gpt-oss-120b'),'llm_configured':bool(os.getenv('LLM_API_KEY') and os.getenv('LLM_BASE_URL') and os.getenv('LLM_ENABLED','false').lower()=='true'),'notification_configured':bool(os.getenv('NOTIFICATION_WEBHOOK_URL')),'timezone':'Africa/Casablanca','booking_horizon_days':60}

class HoursInput(StrictModel):
    opens:int=Field(ge=0,lt=1440)
    closes:int=Field(gt=0,le=1439)
    pause_start:int=Field(ge=0,lt=1440)
    pause_end:int=Field(ge=0,lt=1440)
    closed:bool=False

@app.put('/api/admin/hours/{weekday}')
def save_hours(weekday:int,payload:HoursInput,request:Request):
    current=admin(request)
    if weekday not in range(7) or payload.opens>=payload.closes or payload.pause_start>payload.pause_end:
        raise HTTPException(422,'Horaires invalides.')
    if payload.pause_end>payload.pause_start and not (payload.opens<=payload.pause_start<payload.pause_end<=payload.closes):
        raise HTTPException(422,'La pause doit être comprise dans les horaires.')
    with transaction() as db:
        # Serializes against bookings. Existing confirmed appointments require manual review.
        list(db.scalars(select(Dentist).order_by(Dentist.id).with_for_update()))
        row=db.get(OpeningHour,weekday)
        if not row: raise HTTPException(404,'Jour inconnu.')
        for k,v in payload.model_dump().items(): setattr(row,k,v)
        db.add(Audit(actor=current.id,action='hours.save',resource=str(weekday)))
    return {'ok':True}

@app.get('/api/admin/audit')
def audit(request:Request):
    admin(request)
    with transaction() as db: return [{'action':a.action,'resource':a.resource,'created':iso(a.created)} for a in db.scalars(select(Audit).order_by(Audit.id.desc()).limit(100))]

@app.post('/api/admin/notifications/retry')
def retry_notifications(payload:dict,request:Request):
    current=admin(request)
    with transaction() as db:
        for item in db.scalars(select(Notification).where(Notification.status=='failed')): item.status='pending'; item.attempts=0; item.due=now()
        db.add(Audit(actor=current.id,action='notifications.retry',resource='outbox'))
    return {'ok':True}
