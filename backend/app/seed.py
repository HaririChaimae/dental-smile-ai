from sqlalchemy import select
from .db import Base, engine, transaction, Dentist, Service, Knowledge, OpeningHour
from .config import ROOT

SERVICES = [
('Consultation générale','200 MAD',30,'1'),('Consultation enfant','150 MAD',30,'1'),
('Consultation orthodontique','300 MAD',30,'2'),('Consultation implantologique','350 MAD',45,'3'),
("Consultation d’urgence",'250 MAD',30,'1,3'),('Consultation de contrôle','150 MAD',15,'1'),
('Détartrage simple','350 MAD',30,'1'),('Détartrage et polissage','450 MAD',45,'1'),
("Traitement d’une carie",'400 à 700 MAD',45,'1'),('Obturation composite','500 à 800 MAD',45,'1'),
('Dévitalisation','800 à 1 800 MAD',60,'1'),('Extraction simple','400 MAD',30,'1,3'),
('Extraction chirurgicale','1 000 à 2 000 MAD',60,'3'),('Extraction dent de sagesse','1 200 à 2 500 MAD',60,'3'),
('Blanchiment dentaire','2 000 MAD',90,'1'),('Facette composite','1 500 MAD/dent',60,'1'),
('Facette céramique','3 500 MAD/dent',90,'1'),('Couronne esthétique','À partir de 2 500 MAD',60,'1,3'),
('Bilan orthodontique','500 MAD',45,'2'),('Appareil métallique','8 000 à 12 000 MAD',90,'2'),
('Appareil céramique','12 000 à 16 000 MAD',90,'2'),('Gouttières transparentes','15 000 à 25 000 MAD',60,'2'),
('Contrôle orthodontique','300 MAD',20,'2'),('Contention orthodontique','1 500 MAD',30,'2'),
('Implant dentaire seul','À partir de 6 000 MAD',90,'3'),('Implant avec couronne','À partir de 9 000 MAD — sur devis',0,'3'),
('Couronne zircone','3 000 MAD',60,'3'),('Prothèse amovible','À partir de 2 500 MAD',60,'3'),('Bridge dentaire','Sur devis',60,'3'),
('Radiographie rétro-alvéolaire','100 MAD — sur indication du dentiste',0,'1,3'),
('Radiographie panoramique','250 MAD — sur indication du dentiste',0,'1,3'),
('Bilan radiologique orthodontique','400 MAD — sur indication du dentiste',0,'2')]

def initialize():
    Base.metadata.create_all(engine)
    with transaction() as db:
        if not db.scalar(select(Dentist.id).limit(1)):
            db.add_all([
                Dentist(id=1,name='Dr Sara Amrani',specialty='Dentisterie générale et esthétique',days='0,1,3,4'),
                Dentist(id=2,name='Dr Youssef Bennani',specialty='Orthodontie',days='1,2,5'),
                Dentist(id=3,name='Dr Lina Alaoui',specialty='Implantologie, prothèses et chirurgie',days='0,2,4')])
            db.flush()
            for i,(name,price,duration,dentists) in enumerate(SERVICES,1):
                db.add(Service(id=i,name=name,price=price,duration=duration,dentists=dentists))
        if not db.get(Knowledge,1):
            db.add(Knowledge(id=1,content=(ROOT/'knowledge'/'cabinet.md').read_text(encoding='utf-8')))
        for weekday in range(7):
            if not db.get(OpeningHour,weekday):
                db.add(OpeningHour(weekday=weekday,opens=540,closes=840 if weekday==5 else 1140,pause_start=780 if weekday<5 else 0,pause_end=840 if weekday<5 else 0,closed=weekday==6))
    if engine.dialect.name == 'postgresql':
        # Idempotent migration, including the DB-level overlap exclusion.
        with engine.begin() as conn:
            conn.exec_driver_sql((ROOT/'backend'/'migrations'/'001_postgres.sql').read_text(encoding='utf-8'))
