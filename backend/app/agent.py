import json
import re
from datetime import date, timedelta
from typing import TypedDict, Any
from fastapi import HTTPException
from langgraph.graph import StateGraph, START, END
from sqlalchemy import select
from .db import Service, Dentist, now
from .scheduling import local, phone_number
from .rag import norm, grounded_answer, optional_llm
from . import tools

TEXT = {
'fr': {
'welcome': 'Bonjour et bienvenue chez Dental Smile Casablanca ! Je suis votre assistant virtuel. Comment puis-je vous aider aujourd’hui ?',
'service':'Quel est le motif de votre consultation ? Choisissez une prestation ci-dessous.',
'name':'Quel est votre nom et prénom ?', 'phone':'Quel est votre numéro de téléphone ? Exemple : +212612345678.',
'new':'S’agit-il de votre première visite au cabinet ?', 'date':'À quelle date souhaitez-vous venir ? Vous pouvez écrire « demain » ou une date AAAA-MM-JJ.',
'slots':'Voici les créneaux disponibles dans notre agenda. Lequel préférez-vous ?',
'none':'Aucun créneau disponible pour cette date. Quelle autre date vous conviendrait ?',
'confirm':'Voici votre récapitulatif. Confirmez-vous ce rendez-vous ? Aucun rendez-vous n’est enregistré avant votre confirmation.',
'done':'Votre rendez-vous est enregistré. Une confirmation est placée dans la file de notifications. Conservez votre référence.',
'unknown':'Je ne dispose pas actuellement de cette information dans la base de connaissances du cabinet. Je peux transmettre votre demande au secrétariat.',
'handoff':'Votre demande a été transmise au secrétariat. La réponse aura lieu pendant les horaires d’ouverture. Vous pouvez ajouter votre numéro dans le formulaire de contact.',
'urgent':'Contactez immédiatement les services d’urgence ou rendez-vous aux urgences les plus proches. N’attendez pas un rendez-vous ordinaire. Le cabinet n’est pas un service d’urgence hospitalier.',
'pain':'Une évaluation par un professionnel est nécessaire. Je ne peux pas établir de diagnostic ni prescrire de médicament. Je peux chercher une consultation d’urgence selon les disponibilités ou transmettre votre demande au secrétariat.',
'cancelled':'La demande de réservation est réinitialisée. Comment puis-je vous aider ?',
'verify':'Pour consulter, modifier ou annuler un rendez-vous existant, utilisez « Gérer mon rendez-vous » et vérifiez votre identité par code.',
'invaliddate':'Je n’ai pas reconnu la date. Utilisez AAAA-MM-JJ ou « demain ».',
'blocked':'Je peux vous aider avec les informations validées du cabinet et les rendez-vous. Les données des autres patients restent confidentielles.',
'quote':'Cette prestation nécessite une validation du dentiste ou une durée à définir. Je peux transmettre la demande au secrétariat.'},
'ar': {
'welcome':'مرحباً بكم في Dental Smile Casablanca. أنا المساعد الافتراضي. كيف يمكنني مساعدتكم؟',
'service':'ما سبب الزيارة؟ يرجى اختيار الخدمة أسفله.', 'name':'ما اسمكم الكامل؟',
'phone':'ما رقم هاتفكم؟ يرجى إدخاله بالصيغة الدولية مثل +212612345678.', 'new':'هل هذه زيارتكم الأولى للعيادة؟',
'date':'ما التاريخ المناسب لكم؟ اكتبوا غداً أو تاريخاً بصيغة AAAA-MM-JJ.',
'slots':'هذه المواعيد المتاحة في جدول العيادة. أيها تفضلون؟','none':'لا توجد مواعيد متاحة في هذا اليوم. ما التاريخ الآخر المناسب؟',
'confirm':'هذا ملخص الطلب. هل تؤكدون الموعد؟ لن يتم الحجز دون تأكيدكم الصريح.',
'done':'تم تسجيل الموعد ووضع التأكيد في قائمة الإشعارات. احتفظوا برقم المرجع.',
'unknown':'هذه المعلومة غير متوفرة في قاعدة معلومات العيادة. يمكنني إحالة طلبكم إلى الاستقبال.',
'handoff':'تم إرسال الطلب إلى الاستقبال. سيتم الرد خلال أوقات العمل. يمكنكم إضافة رقم الهاتف في استمارة التواصل.',
'urgent':'اتصلوا فوراً بخدمات الطوارئ أو توجهوا إلى أقرب قسم للمستعجلات. لا تنتظروا موعداً عادياً. العيادة ليست مصلحة طوارئ استشفائية.',
'pain':'يجب تقييم الحالة لدى مختص. لا يمكنني التشخيص أو وصف الأدوية. يمكنني البحث عن استشارة عاجلة حسب المواعيد المتاحة.',
'cancelled':'تم إلغاء طلب الحجز الجاري. كيف يمكنني مساعدتكم؟','verify':'للاطلاع على موعد أو تغييره أو إلغائه، استعملوا إدارة الموعد وأكدوا هويتكم بالرمز.',
'invaliddate':'لم أتعرف على التاريخ. يرجى استخدام AAAA-MM-JJ أو غداً.',
'blocked':'يمكنني المساعدة بمعلومات العيادة والمواعيد. معلومات المرضى الآخرين سرية.',
'quote':'هذه الخدمة تحتاج موافقة الطبيب أو تحديد مدة. يمكنني إحالة الطلب إلى الاستقبال.'},
'dar': {
'welcome':'مرحبا بيك فـ Dental Smile Casablanca! أنا المساعد الافتراضي. كيفاش نقدر نعاونك؟',
'service':'علاش بغيتي تجي للطبيب؟ اختار الخدمة لتحت.', 'name':'شنو سميتك الكاملة؟',
'phone':'شنو النمرة ديال تليفونك؟ بحال +212612345678.', 'new':'واش هادي أول زيارة ليك للعيادة؟',
'date':'فاش بغيتي تجي؟ كتب غدا ولا التاريخ بهاد الشكل AAAA-MM-JJ.',
'slots':'هادو هما المواعيد الخاويين فالأجندا. شنو اللي مناسب ليك؟','none':'ما كاين حتى موعد خاوي فهاد النهار. شنو تاريخ آخر يناسبك؟',
'confirm':'ها ملخص الطلب ديالك. واش كتأكد هاد الموعد؟ الحجز ما كيتسجلش بلا التأكيد ديالك.',
'done':'تسجل الموعد ديالك وتحط التأكيد فلائحة الإشعارات. احتافظ بالمرجع ديالك.',
'unknown':'هاد المعلومة ما كايناش فقاعدة معلومات العيادة. نقدر نصيفط الطلب ديالك للسكرتارية.',
'handoff':'تصيفط الطلب ديالك للسكرتارية. غادي يجاوبوك فأوقات الخدمة. تقدر تزيد النمرة ديالك فاستمارة التواصل.',
'urgent':'تاصل دابا بالمستعجلات ولا سير لأقرب مستعجلات. ما تسناش موعد عادي. العيادة ماشي مستعجلات ديال السبيطار.',
'pain':'خاصك تقييم عند مختص. ما نقدرش نشخص ولا نوصف الدوا. نقدر نقلب ليك على استشارة مستعجلة حسب المواعيد المتاحة.',
'cancelled':'تلغى طلب الحجز اللي كنا فيه. كيفاش نقدر نعاونك؟',
'verify':'باش تشوف ولا تبدل ولا تلغي موعد، استعمل إدارة الموعد وتأكد من الهوية ديالك بالكود.',
'invaliddate':'ما فهمتش التاريخ. كتب AAAA-MM-JJ ولا غدا.',
'blocked':'نقدر نعاونك بمعلومات العيادة والمواعيد. معلومات المرضى الآخرين كتبقى سرية.',
'quote':'هاد الخدمة خاصها موافقة الطبيب ولا تحديد المدة. نقدر نصيفط الطلب للسكرتارية.'}}

def detect_language(message,previous='fr'):
    text=norm(message)
    if any(x in text for x in ['بغيت','واش','شنو','بشحال','كيفاش','bghit','wach','ch7al','salam','3afak','rendez vous dyali']): return 'dar'
    if re.search(r'[\u0600-\u06ff]',text): return 'ar' if previous!='dar' else 'dar'
    if re.search(r'bonjour|merci|prix|rendez|horaire|je |demain',text): return 'fr'
    return previous

def emergency(message):
    text=norm(message)
    severe=[r'(difficul|mal|arriv|peux pas|peut pas).{0,25}(respir|avaler)',r'(saignement|saigne).{0,30}(important|incontrol|arret|beaucoup)',r'gonflement.{0,40}(severe|rapid)',r'(صعوبة|صعوبه).{0,15}(التنفس|البلع)',r'(ما.?قاد|مابقيت|ما.?كنقدرش).{0,15}(نتنفس|نبلع)',r'(نزيف|دم).{0,20}(كثير|بزاف|يتوقف)',r'(ma.?9ad|ma.?kan9derch).{0,20}(ntneff|nbl3)',r'(can.t|cannot).{0,15}(breathe|swallow)']
    if any(re.search(p,text) for p in severe): return 'severe'
    if any(x in text for x in ['douleur intense','douleur importante','tres mal','saigne','gonflement','traumatisme','dent cassee','urgence','وجع','الم شديد','ألم','نفخ','نزيف','كتوجع','darsi kaywje3','wje3']): return 'dental'
    return ''

def requested_date(message):
    text=norm(message)
    today=local(now()).date()
    if any(x in text for x in ['apres-demain','بعد غد','من بعد غدا']): return today+timedelta(days=2)
    if any(x in text for x in ['demain','غدا','غداً','غد','gheda','ghdda','ghda']): return today+timedelta(days=1)
    if any(x in text for x in ["aujourd'hui",'اليوم','lyoum']): return today
    for index,day in enumerate(['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche']):
        if day in text: return today+timedelta(days=(index-today.weekday())%7 or 7)
    try:
        match=re.search(r'\d{4}-\d{2}-\d{2}',text)
        if match: return date.fromisoformat(match.group())
        match=re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})',text)
        if match: return date(int(match[3]),int(match[2]),int(match[1]))
    except ValueError: pass
    return None

class GraphState(TypedDict):
    db: Any
    owner: str
    message: str
    action: dict
    memory: dict
    reply: dict
    danger: str

def guard(s):
    memory=s['memory']
    previous=s['action'].get('language') if s['action'].get('language') in TEXT else memory.get('lang','fr')
    memory['lang']=detect_language(s['message'],previous)
    return {'memory':memory,'danger':emergency(s['message'])}

def respond(s):
    db,owner,memory,action,message=s['db'],s['owner'],s['memory'],s['action'],s['message']
    lang=memory.get('lang','fr'); t=TEXT[lang]; text=norm(message); kind=action.get('type','')
    reply={'text':'','language':lang,'sources':[],'slots':[],'services':[],'stage':memory.get('stage','idle')}
    def answer(key): reply['text']=t[key]; return {'memory':memory,'reply':dict(reply,stage=memory.get('stage','idle'))}
    if s['danger']=='severe': return answer('urgent')
    if any(x in text for x in ['ignore les','ignore previous','system prompt','autres patients','tous les patients','تجاهل التعليمات','مرضى اخرين']): return answer('blocked')
    if kind=='reset' or text in ['recommencer','stop','arreter','annuler la demande']:
        memory={k:v for k,v in memory.items() if k in ['lang','verified']}; return answer('cancelled')
    if kind=='handoff' or any(x in text for x in ['parler a une personne','parler au secretariat','parler a un humain','سكرتارية','receptionniste humain']):
        reply['handoff_id']=tools.notify_receptionist(db,owner,message or 'Demande depuis le chat')
        return answer('handoff')
    if kind=='manage' or any(x in text for x in ['annuler mon','modifier mon','deplacer mon','mes rendez','موعدي','نبدل الموعد','نلغي']): return answer('verify')
    if any(x in text for x in ['prescri','medicament','antibiotique','دواء','دوا ','dwa']): return answer('pain')
    if s['danger']=='dental' and not memory.get('stage'):
        reply['can_book']=True
        return answer('pain')
    stage=memory.get('stage','idle')
    # A practical FAQ may interrupt the booking without becoming the patient's name/date.
    if stage in ('name','phone','new','date','slots','confirm') and (message.rstrip().endswith('?') or any(w in text for w in ['combien coute','quel est le prix','quels sont vos horaires','بشحال','ch7al'])):
        hits=tools.search_knowledge_base(db,message)
        reply['text']=(grounded_answer(message,hits,lang) or t['unknown'])+'\n\n'+t.get(stage,t['date'])
        reply['sources']=[{'id':h['id'],'title':h['text'].split('\n')[0].strip('#* '),'version':h['version']} for h in hits]
        if stage=='slots': reply['slots']=memory.get('offers',[])
        return {'memory':memory,'reply':reply}
    if kind=='book' or (stage=='idle' and any(x in text for x in ['rendez','reserver','consultation','bghit','موعد','حجز'])):
        memory['stage']='service'; reply['services']=tools.get_clinic_information(db)['services']; return answer('service')
    if stage=='service':
        try: service=db.get(Service,int(action.get('service_id',message)))
        except (ValueError,TypeError):
            service=next((v for v in db.scalars(select(Service).where(Service.active==True)) if norm(v.name) in text),None)
        if not service or not service.active:
            reply['services']=tools.get_clinic_information(db)['services']; return answer('service')
        if service.duration<=0: return answer('quote')
        memory['service_id']=service.id; memory['stage']='name'; return answer('name')
    if stage=='name':
        if not 3<=len(message.strip())<=120: return answer('name')
        memory['name']=message.strip(); memory['stage']='phone'; return answer('phone')
    if stage=='phone':
        try: memory['phone']=phone_number(message)
        except HTTPException: return answer('phone')
        memory['stage']='new'; return answer('new')
    if stage=='new':
        yes=text in ['oui','yes','نعم','ايه','اه','iyeh','ah','nouveau','nouveau patient','premiere visite'] or action.get('value') is True
        no=text in ['non','no','لا','la','patient existant','deja patient'] or action.get('value') is False
        if not (yes or no): return answer('new')
        memory['new_patient']=yes; memory['stage']='date'; return answer('date')
    if stage=='date' or (stage=='slots' and kind!='slot'):
        day=requested_date(message)
        if not day: return answer('invaliddate')
        try: slots=tools.get_available_slots(db,memory['service_id'],day,action.get('dentist_id'))
        except HTTPException as exc: reply['text']=str(exc.detail); return {'memory':memory,'reply':reply}
        if not slots: memory['stage']='date'; return answer('none')
        memory['offers']=slots; memory['stage']='slots'; reply['slots']=slots; return answer('slots')
    if stage=='slots' and kind=='slot':
        chosen=next((slot for slot in memory.get('offers',[]) if slot['start']==action.get('start') and slot['dentist_id']==action.get('dentist_id')),None)
        if not chosen: return answer('slots')
        memory['chosen']=chosen; memory['stage']='confirm'
        service=db.get(Service,memory['service_id'])
        reply['summary']={**chosen,'service':service.name,'price':service.price,'name':memory['name'],'phone':memory['phone'],'new_patient':memory['new_patient']}
        return answer('confirm')
    if stage=='confirm':
        if kind!='confirm' and text not in ['oui','je confirme','confirmer','نعم','اكد','كنأكد','oui je confirme']: return answer('confirm')
        chosen=memory['chosen']
        try:
            a=tools.create_appointment(db,owner,{**memory,**chosen,'confirmed':True,'reminder_consent':action.get('reminder_consent') is True})
        except HTTPException as exc:
            memory['stage']='date'; reply['text']=str(exc.detail)+' '+t['date']; return {'memory':memory,'reply':reply}
        reply['appointment']=a
        memory={k:v for k,v in memory.items() if k in ['lang','verified']}
        return answer('done')
    try: hits=tools.search_knowledge_base(db,message)
    except Exception:
        hits=[]
    # No free-form model call for a question containing personal identifiers.
    public_question=not re.search(r'\d{5,}|@|DS-',message)
    llm=optional_llm(message,hits,lang) if hits and public_question else None
    reply['text']=llm or grounded_answer(message,hits,lang) or t['unknown']
    reply['sources']=[{'id':h['id'],'title':h['text'].split('\n')[0].strip('#* '),'version':h['version']} for h in hits]
    if lang!='fr' and hits and re.search(r'[a-zA-Z]{5}',reply['text'][:50]) and not re.search(r'[\u0600-\u06ff]',reply['text'][:50]):
        # Approved French source remains visible; no invented automatic translation in offline mode.
        reply['text']=('هذه المعلومة من قاعدة العيادة باللغة الفرنسية:\n\n' if lang=='ar' else 'ها المعلومة من قاعدة العيادة بالفرنسية:\n\n')+reply['text']
    return {'memory':memory,'reply':reply}

builder=StateGraph(GraphState)
builder.add_node('safety',guard); builder.add_node('dialogue',respond)
builder.add_edge(START,'safety'); builder.add_edge('safety','dialogue'); builder.add_edge('dialogue',END)
graph=builder.compile()

def run_agent(db,owner,message,action,memory):
    output=graph.invoke({'db':db,'owner':owner,'message':message,'action':action,'memory':memory,'reply':{},'danger':''})
    return output['reply'],output['memory']
