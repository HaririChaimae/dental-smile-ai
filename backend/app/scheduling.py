import re
import secrets
from datetime import datetime, date, time, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import select, or_
from .config import TZ
from .db import Appointment, Dentist, Service, Closure, OpeningHour, Audit, now, transaction

def phone_number(value):
    value = re.sub(r'[\s().-]','',value)
    if re.fullmatch(r'0[5-7]\d{8}',value): value = '+212'+value[1:]
    if not re.fullmatch(r'\+[1-9]\d{8,14}',value): raise HTTPException(422,'Numéro requis au format international, par exemple +212612345678.')
    return value

def parse_start(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z','+00:00'))
        if dt.tzinfo is None: raise ValueError()
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError,TypeError): raise HTTPException(422,'Date et heure avec fuseau horaire requises.')

def local(dt): return dt.replace(tzinfo=timezone.utc).astimezone(TZ)
def iso(dt): return local(dt).isoformat()

def valid_slot(db, service, dentist, start, exclude=None):
    if not service or not service.active or service.duration <= 0: return False
    if not dentist or not dentist.active or str(dentist.id) not in service.dentists.split(','): return False
    end = start + timedelta(minutes=service.duration)
    beginning, ending = local(start), local(end)
    today = local(now()).date()
    if start <= now() or not (today <= beginning.date() <= today+timedelta(days=60)): return False
    if beginning.date() != ending.date() or beginning.weekday() not in [int(x) for x in dentist.days.split(',')]: return False
    hours=db.get(OpeningHour,beginning.weekday())
    if not hours or hours.closed or beginning.second or beginning.microsecond or beginning.minute % 5: return False
    start_min,end_min=beginning.hour*60+beginning.minute,ending.hour*60+ending.minute
    if start_min<hours.opens or end_min>hours.closes: return False
    if hours.pause_end>hours.pause_start and start_min<hours.pause_end and end_min>hours.pause_start: return False
    if db.scalar(select(Closure.id).where(or_(Closure.dentist_id==None,Closure.dentist_id==dentist.id),Closure.start<end,Closure.end>start).limit(1)): return False
    query = select(Appointment.id).where(Appointment.dentist_id==dentist.id,Appointment.status=='confirmed',Appointment.start<end,Appointment.end>start)
    if exclude: query = query.where(Appointment.id!=exclude)
    return db.scalar(query.limit(1)) is None

def get_available_slots(db, service_id, day, dentist_id=None, exclude=None):
    service = db.get(Service,service_id)
    if not service or not service.active: raise HTTPException(404,'Prestation introuvable.')
    if service.duration <= 0: return []
    today = local(now()).date()
    if not (today <= day <= today+timedelta(days=60)): raise HTTPException(422,'Choisissez une date dans les 60 prochains jours.')
    dentists = list(db.scalars(select(Dentist).where(Dentist.active==True).order_by(Dentist.id)))
    slots=[]
    hours=db.get(OpeningHour,day.weekday())
    if not hours or hours.closed: return []
    for minute in range(hours.opens,hours.closes,15):
        start = datetime.combine(day,time(minute//60,minute%60),TZ).astimezone(timezone.utc).replace(tzinfo=None)
        for dentist in dentists:
            if dentist_id and dentist_id!=dentist.id: continue
            if valid_slot(db,service,dentist,start,exclude):
                slots.append({'start':iso(start),'dentist_id':dentist.id,'dentist':dentist.name,'duration':service.duration})
                if len(slots)==3: return slots
    return slots

def serialize(db, a):
    service, dentist = db.get(Service,a.service_id), db.get(Dentist,a.dentist_id)
    return {'id':a.id,'name':a.name,'phone':a.phone,'service_id':a.service_id,'service':service.name,'dentist_id':a.dentist_id,'dentist':dentist.name,'start':iso(a.start),'end':iso(a.end),'status':a.status,'new_patient':a.new_patient,'reminder_consent':a.reminder_consent}

def lock_dentist(db, dentist_id):
    return db.scalar(select(Dentist).where(Dentist.id==dentist_id).with_for_update())

def create_appointment(db, owner, data):
    if data.get('confirmed') is not True: raise HTTPException(422,'Confirmation explicite requise.')
    service = db.get(Service,data['service_id'])
    dentist = lock_dentist(db,data['dentist_id'])
    start = parse_start(data['start'])
    if not valid_slot(db,service,dentist,start): raise HTTPException(409,'Ce créneau n’est plus disponible. Choisissez un autre créneau.')
    name = data['name'].strip()
    if len(name)<3 or len(name)>120: raise HTTPException(422,'Nom complet requis (3 à 120 caractères).')
    a = Appointment(id='DS-'+secrets.token_hex(6).upper(),owner=owner,name=name,phone=phone_number(data['phone']),service_id=service.id,dentist_id=dentist.id,start=start,end=start+timedelta(minutes=service.duration),new_patient=data.get('new_patient',True),reminder_consent=data.get('reminder_consent',False))
    db.add(a); db.flush()
    db.add(Audit(actor=owner,action='appointment.create',resource=a.id))
    from .notifications import send_confirmation
    send_confirmation(db,a,'confirmation')
    return serialize(db,a)

def reschedule_appointment(db, owner, a, data):
    if data.get('confirmed') is not True: raise HTTPException(422,'Confirmation explicite requise.')
    # Lock old and new dentists in stable order to prevent cross-reschedule deadlocks.
    for did in sorted(set([a.dentist_id,data['dentist_id']])): lock_dentist(db,did)
    db.refresh(a)
    if a.status!='confirmed': raise HTTPException(409,'Rendez-vous annulé.')
    service, dentist = db.get(Service,a.service_id),db.get(Dentist,data['dentist_id'])
    start = parse_start(data['start'])
    if not valid_slot(db,service,dentist,start,a.id): raise HTTPException(409,'Ce créneau n’est plus disponible.')
    from .notifications import cancel_pending, send_confirmation
    cancel_pending(db,a.id)
    a.start=start; a.end=start+timedelta(minutes=service.duration); a.dentist_id=dentist.id
    db.add(Audit(actor=owner,action='appointment.reschedule',resource=a.id)); db.flush()
    send_confirmation(db,a,'modification')
    return serialize(db,a)

def cancel_appointment(db, owner, a):
    lock_dentist(db,a.dentist_id); db.refresh(a)
    if a.status=='cancelled': return serialize(db,a)
    from .notifications import cancel_pending,send_confirmation
    cancel_pending(db,a.id); a.status='cancelled'
    db.add(Audit(actor=owner,action='appointment.cancel',resource=a.id)); db.flush()
    send_confirmation(db,a,'annulation')
    return serialize(db,a)
