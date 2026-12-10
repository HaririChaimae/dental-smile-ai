from contextlib import contextmanager
from datetime import datetime, timezone
from sqlalchemy import create_engine, event, String, Text, Integer, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from .config import ROOT, DATABASE_URL

(ROOT / 'data').mkdir(exist_ok=True)
engine = create_engine(DATABASE_URL, connect_args={'check_same_thread': False, 'timeout': 30} if DATABASE_URL.startswith('sqlite') else {}, pool_pre_ping=True)
if engine.dialect.name == 'sqlite':
    @event.listens_for(engine, 'connect')
    def sqlite_setup(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA journal_mode=WAL')
SessionLocal = sessionmaker(engine, expire_on_commit=False)

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase): pass

class Dentist(Base):
    __tablename__ = 'dentists'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    specialty: Mapped[str] = mapped_column(String(200))
    days: Mapped[str] = mapped_column(String(30))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Service(Base):
    __tablename__ = 'services'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    price: Mapped[str] = mapped_column(String(100))
    duration: Mapped[int] = mapped_column(Integer)
    dentists: Mapped[str] = mapped_column(String(100))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class PatientSession(Base):
    __tablename__ = 'sessions'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    role: Mapped[str] = mapped_column(String(20), default='patient')
    expires: Mapped[datetime] = mapped_column(DateTime)
    state: Mapped[str] = mapped_column(Text, default='{}')

class Appointment(Base):
    __tablename__ = 'appointments'
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), ForeignKey('sessions.id'))
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), index=True)
    service_id: Mapped[int] = mapped_column(ForeignKey('services.id'))
    dentist_id: Mapped[int] = mapped_column(ForeignKey('dentists.id'))
    start: Mapped[datetime] = mapped_column(DateTime, index=True)
    end: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default='confirmed')
    new_patient: Mapped[bool] = mapped_column(Boolean, default=True)
    reminder_consent: Mapped[bool] = mapped_column(Boolean, default=False)

class Closure(Base):
    __tablename__ = 'closures'
    id: Mapped[int] = mapped_column(primary_key=True)
    dentist_id: Mapped[int | None] = mapped_column(ForeignKey('dentists.id'), nullable=True)
    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime] = mapped_column(DateTime)
    reason: Mapped[str] = mapped_column(String(200))

class OpeningHour(Base):
    __tablename__ = 'opening_hours'
    weekday: Mapped[int] = mapped_column(primary_key=True)
    opens: Mapped[int] = mapped_column(Integer, default=540)
    closes: Mapped[int] = mapped_column(Integer, default=1140)
    pause_start: Mapped[int] = mapped_column(Integer, default=780)
    pause_end: Mapped[int] = mapped_column(Integer, default=840)
    closed: Mapped[bool] = mapped_column(Boolean, default=False)

class Knowledge(Base):
    __tablename__ = 'knowledge'
    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    content: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)

class Notification(Base):
    __tablename__ = 'notifications'
    __table_args__ = (UniqueConstraint('dedupe'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dedupe: Mapped[str] = mapped_column(String(200))
    channel: Mapped[str] = mapped_column(String(30), default='sms')
    recipient: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default='pending')
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    due: Mapped[datetime] = mapped_column(DateTime, default=now)
    appointment_id: Mapped[str | None] = mapped_column(String(32), nullable=True)

class Handoff(Base):
    __tablename__ = 'handoffs'
    id: Mapped[int] = mapped_column(primary_key=True)
    owner: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text)
    contact: Mapped[str] = mapped_column(String(100), default='')
    status: Mapped[str] = mapped_column(String(20), default='open')
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class Verification(Base):
    __tablename__ = 'verifications'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64))
    appointment_id: Mapped[str] = mapped_column(String(32))
    code_hash: Mapped[str] = mapped_column(String(64))
    expires: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[bool] = mapped_column(Boolean, default=False)

class Audit(Base):
    __tablename__ = 'audit'
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(60))
    resource: Mapped[str] = mapped_column(String(100))
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class RateLimit(Base):
    __tablename__ = 'rate_limits'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)
    reset: Mapped[datetime] = mapped_column(DateTime)

@contextmanager
def transaction():
    with SessionLocal() as db:
        try:
            if engine.dialect.name == 'sqlite': db.connection().exec_driver_sql('BEGIN IMMEDIATE')
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
