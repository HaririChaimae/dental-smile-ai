"""Explicit local maintenance commands; never executed by the language model."""
import argparse
import os
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path
from cryptography.fernet import Fernet
from .config import DATABASE_URL, ROOT

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['migrate','backup','restore','key'])
    parser.add_argument('--file',type=Path)
    parser.add_argument('--confirm-overwrite',action='store_true')
    args=parser.parse_args()
    if args.command=='key': print(Fernet.generate_key().decode()); return
    if args.command=='migrate':
        from .seed import initialize
        initialize(); print('Schéma initial et données de démonstration prêts.'); return
    key=os.getenv('BACKUP_KEY','')
    if not key: parser.error('BACKUP_KEY requis. Générez-le avec la commande key et conservez-le séparément.')
    cipher=Fernet(key.encode())
    if not args.file: parser.error('--file requis (sauvegarde chiffrée).')
    target=args.file.resolve()
    # SQLite online backup is consistent. PostgreSQL dump/restore requires pg tools installed.
    from sqlalchemy.engine import make_url
    url=make_url(DATABASE_URL)
    if args.command=='restore' and not args.confirm_overwrite: parser.error('Arrêtez les serveurs, vérifiez la destination, puis utilisez --confirm-overwrite.')
    with tempfile.TemporaryDirectory() as folder:
        temporary=Path(folder)/'database'
        if args.command=='backup':
            if target.exists(): parser.error('Le fichier existe déjà. Choisissez un nouveau nom.')
            if url.drivername.startswith('sqlite'):
                if not Path(url.database).is_file(): parser.error('Base SQLite inexistante. Initialisez le projet avant la sauvegarde.')
                with closing(sqlite3.connect(url.database)) as source,closing(sqlite3.connect(temporary)) as dest: source.backup(dest)
            else:
                env={**os.environ,'PGPASSWORD':url.password or ''}
                subprocess.run(['pg_dump','-h',url.host,'-p',str(url.port or 5432),'-U',url.username,'-d',url.database,'-Fc','-f',str(temporary)],env=env,check=True)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(cipher.encrypt(temporary.read_bytes()))
            print('Sauvegarde chiffrée créée :',target)
        else:
            temporary.write_bytes(cipher.decrypt(target.read_bytes()))
            if url.drivername.startswith('sqlite'):
                with closing(sqlite3.connect(temporary)) as source,closing(sqlite3.connect(url.database)) as dest:
                    if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('Sauvegarde invalide')
                    source.backup(dest)
            else:
                env={**os.environ,'PGPASSWORD':url.password or ''}
                subprocess.run(['pg_restore','-h',url.host,'-p',str(url.port or 5432),'-U',url.username,'-d',url.database,'--clean','--if-exists','--single-transaction',str(temporary)],env=env,check=True)
            print('Restauration terminée. Redémarrez les serveurs.')

if __name__=='__main__': main()
