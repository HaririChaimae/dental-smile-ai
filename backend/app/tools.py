"""Business tools: only the backend can execute mutations."""
from sqlalchemy import select
from .db import Knowledge, Dentist, Service, Handoff, Audit, OpeningHour
from .rag import search_knowledge_base
from .scheduling import get_available_slots, create_appointment, reschedule_appointment, cancel_appointment
from .notifications import send_confirmation
from .security import check_verified

def get_clinic_information(db):
    from .scheduling import local
    from .db import now
    return {'name':'Dental Smile Casablanca','timezone':'Africa/Casablanca','today':local(now()).date().isoformat(),'prototype':True,'knowledge_version':db.get(Knowledge,1).version,
            'hours':[{'weekday':h.weekday,'opens':h.opens,'closes':h.closes,'pause_start':h.pause_start,'pause_end':h.pause_end,'closed':h.closed} for h in db.scalars(select(OpeningHour).order_by(OpeningHour.weekday))],
            'dentists':[{'id':d.id,'name':d.name,'specialty':d.specialty,'days':d.days,'active':d.active} for d in db.scalars(select(Dentist).order_by(Dentist.id))],
            'services':[{'id':s.id,'name':s.name,'price':s.price,'duration':s.duration,'dentists':s.dentists,'active':s.active} for s in db.scalars(select(Service).order_by(Service.id))]}

def find_appointment(db,owner,ref):
    from .db import Appointment
    from fastapi import HTTPException
    check_verified(db,owner,ref)
    a=db.get(Appointment,ref)
    if not a: raise HTTPException(404,'Rendez-vous introuvable.')
    return a

def notify_receptionist(db,owner,message,contact=''):
    item=Handoff(owner=owner,message=message[:2000],contact=contact[:100])
    db.add(item); db.flush()
    db.add(Audit(actor=owner,action='handoff.create',resource=str(item.id)))
    import os
    recipient=os.getenv('RECEPTION_NOTIFICATION_TO','')
    if recipient:
        from .notifications import enqueue
        enqueue(db,recipient,f'Nouvelle demande Dental Smile #{item.id}. Consultez le tableau de bord sécurisé.',channel=os.getenv('RECEPTION_NOTIFICATION_CHANNEL','email'))
    return item.id
