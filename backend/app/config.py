import os
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')
DEMO = os.getenv('DEMO_MODE', 'true').lower() == 'true'
DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///' + str(ROOT / 'data' / 'dental.db').replace('\\', '/'))
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'DentalDemo!2026' if DEMO else '')
RECEPTION_PASSWORD = os.getenv('RECEPTION_PASSWORD', 'AccueilDemo!2026' if DEMO else '')
SECURE_COOKIE = os.getenv('SECURE_COOKIE', 'false' if DEMO else 'true').lower() == 'true'
ORIGINS = os.getenv('ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(',')
TZ = ZoneInfo('Africa/Casablanca')
if not DEMO and (len(ADMIN_PASSWORD) < 16 or len(RECEPTION_PASSWORD) < 16 or ADMIN_PASSWORD == RECEPTION_PASSWORD):
    raise RuntimeError('Configurer deux mots de passe distincts de 16 caractères minimum avant de désactiver la démo.')
