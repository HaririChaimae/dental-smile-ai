import hashlib
import hmac
import json
import secrets
from datetime import timedelta, timezone
from fastapi import HTTPException, Request, Response
from .config import DEMO, ADMIN_PASSWORD, RECEPTION_PASSWORD, SECURE_COOKIE
from .db import transaction, PatientSession, RateLimit, now

def digest(value): return hashlib.sha256(value.encode()).hexdigest()

def session(request: Request, response: Response):
    token = request.cookies.get('dental_session', '')
    key = digest(token)
    with transaction() as db:
        current = db.get(PatientSession,key) if token else None
        if current and current.expires > now():
            return current
        token = secrets.token_urlsafe(32)
        current = PatientSession(id=digest(token),role='patient',expires=now()+timedelta(hours=12),state='{}')
        db.add(current)
        response.set_cookie('dental_session',token,httponly=True,secure=SECURE_COOKIE,samesite='strict',max_age=43200,path='/')
        return current

def staff(request: Request):
    token = request.cookies.get('dental_session','')
    with transaction() as db:
        current = db.get(PatientSession,digest(token))
        if not current or current.expires <= now() or current.role not in ('admin','receptionist'):
            raise HTTPException(401,'Connexion requise.')
        return current

def admin(request: Request):
    current = staff(request)
    if current.role != 'admin': raise HTTPException(403,'Droit administrateur requis.')
    return current

def login(request, response, username, password):
    role, expected = ('admin',ADMIN_PASSWORD) if username == 'admin' else ('receptionist',RECEPTION_PASSWORD) if username == 'reception' else ('','')
    # Constant-time password comparison. Passwords are provided through environment, never stored in SQL.
    if not role or not hmac.compare_digest(digest(password),digest(expected)):
        raise HTTPException(401,'Identifiants incorrects.')
    token = secrets.token_urlsafe(32)
    with transaction() as db:
        old = db.get(PatientSession,digest(request.cookies.get('dental_session','')))
        if old: old.expires = now()
        db.add(PatientSession(id=digest(token),role=role,expires=now()+timedelta(hours=8),state='{}'))
    response.set_cookie('dental_session',token,httponly=True,secure=SECURE_COOKIE,samesite='strict',max_age=28800,path='/')
    return {'role':role}

def limit(key, maximum=60, seconds=60):
    key = digest(key)
    with transaction() as db:
        item = db.get(RateLimit,key)
        if not item:
            item = RateLimit(id=key,count=0,reset=now()+timedelta(seconds=seconds)); db.add(item)
        elif item.reset < now(): item.count=0; item.reset=now()+timedelta(seconds=seconds)
        if item.count >= maximum: raise HTTPException(429,'Trop de demandes. Réessayez dans quelques instants.')
        item.count += 1

def check_verified(db, owner, ref):
    current = db.get(PatientSession,owner)
    verified = json.loads(current.state).get('verified',{})
    if verified.get(ref,0) < now().replace(tzinfo=timezone.utc).timestamp():
        raise HTTPException(403,'Vérifiez votre identité avec le code à usage unique.')
