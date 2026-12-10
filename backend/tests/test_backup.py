import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet, InvalidToken
from backend.tests import environment
from backend.app import manage

class BackupTests(unittest.TestCase):
    def test_encrypted_backup_and_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            database=Path(folder)/'local.db';backup=Path(folder)/'copy.enc'
            with closing(sqlite3.connect(database)) as db, db:
                db.execute('create table marker (value integer)');db.execute('insert into marker values (42)')
            with patch.object(manage,'DATABASE_URL','sqlite:///'+str(database).replace('\\','/')),patch.dict(os.environ,{'BACKUP_KEY':Fernet.generate_key().decode()}):
                with patch('sys.argv',['manage','backup','--file',str(backup)]):manage.main()
                self.assertFalse(backup.read_bytes().startswith(b'SQLite'))
                with closing(sqlite3.connect(database)) as db, db:db.execute('update marker set value=99')
                with patch('sys.argv',['manage','restore','--file',str(backup),'--confirm-overwrite']):manage.main()
                with closing(sqlite3.connect(database)) as db:self.assertEqual(db.execute('select value from marker').fetchone()[0],42)
                with patch.dict(os.environ,{'BACKUP_KEY':Fernet.generate_key().decode()}),patch('sys.argv',['manage','restore','--file',str(backup),'--confirm-overwrite']):
                    with self.assertRaises(InvalidToken):manage.main()
