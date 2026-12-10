import os
import uuid
from datetime import timedelta
import httpx
from sqlalchemy import select
from .config import DEMO
from .db import Notification, Appointment, Service, now, transaction
from .scheduling import local

def enqueue(db,recipient,body,dedupe=None,due=None,appointment_id=None,channel='sms'):
    db.add(Notification(recipient=recipient,body=body,dedupe=dedupe or str(uuid.uuid4()),due=due or now(),appointment_id=appointment_id,channel=channel))

def cancel_pending(db, ref):
    for n in db.scalars(select(Notification).where(Notification.appointment_id==ref,Notification.status=='pending')): n.status='cancelled'

def send_confirmation(db,a,event):
    when = local(a.start).strftime('%d/%m/%Y à %H:%M')
    service = db.get(Service,a.service_id).name
    enqueue(db,a.phone,f'Dental Smile (prototype) : {event} {a.id}, {when}, {service}. Arrivez {15 if a.new_patient else 10} min avant.',appointment_id=a.id)
    if event!='annulation' and a.reminder_consent and a.start-timedelta(hours=24)>now():
        enqueue(db,a.phone,f'Rappel Dental Smile (prototype) : rendez-vous {a.id} demain à {local(a.start):%H:%M}.',due=a.start-timedelta(hours=24),appointment_id=a.id)

def deliver_due():
    # Transaction serializes workers. Webhook providers must honor Idempotency-Key.
    with transaction() as db:
        items=list(db.scalars(select(Notification).where(Notification.status=='pending',Notification.due<=now(),Notification.attempts<5).with_for_update(skip_locked=True).limit(30)))
        for n in items:
            n.attempts+=1
            if DEMO:
                n.status='simulated'
                continue
            url=os.getenv('NOTIFICATION_WEBHOOK_URL','')
            key=os.getenv('NOTIFICATION_WEBHOOK_TOKEN','')
            if not url.startswith('https://') or not key:
                n.status='failed'; continue
            try:
                r=httpx.post(url,json={'channel':n.channel,'to':n.recipient,'message':n.body},headers={'Authorization':f'Bearer {key}','Idempotency-Key':n.dedupe},timeout=8)
                r.raise_for_status(); n.status='sent'
            except (httpx.HTTPError,ValueError):
                n.due=now()+timedelta(minutes=min(60,2**n.attempts))
                if n.attempts>=5: n.status='failed'
        return len(items)
