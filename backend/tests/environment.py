"""Must load before *any* app module, including management commands."""
import os
import tempfile
from pathlib import Path

folder=tempfile.TemporaryDirectory(prefix='dental-tests-')
database=Path(folder.name)/'tests.db'
os.environ['DATABASE_URL']='sqlite:///'+str(database).replace('\\','/')
os.environ['DEMO_MODE']='true'
os.environ['RAG_MODE']='lexical'
os.environ['ADMIN_PASSWORD']='DentalDemo!2026'
os.environ['RECEPTION_PASSWORD']='AccueilDemo!2026'
os.environ['LLM_ENABLED']='false'
