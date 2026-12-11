"""Count recently visible installations without sending machine or account identifiers."""
import json
import secrets
import threading
import time
from urllib.request import Request, urlopen

ENDPOINT = 'https://script.google.com/macros/s/AKfycbx6j-R7Eli8wrFb2h54TNMQnx2u8srQ5vfQFJRL83xT8Hn6Ul_mTlbF_TZFTepFRkaH/exec'
lock = threading.Lock()
next_attempt = 0
last_count = None


def session_key(db, now):
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS presence_session(id INTEGER PRIMARY KEY, token TEXT, seen INTEGER)')
        row = db.execute('SELECT token, seen FROM presence_session WHERE id=1').fetchone()
        token = row[0] if row and 0 <= now - row[1] < 180 else secrets.token_hex(16)
        db.execute('INSERT OR REPLACE INTO presence_session VALUES(1,?,?)', (token, now))
    return token


def heartbeat(db, fetch=urlopen):
    global next_attempt, last_count
    with lock:
        if time.monotonic() < next_attempt:
            return last_count
        token = session_key(db, int(time.time()))
        request = Request(ENDPOINT, data=token.encode('ascii'), headers={'Content-Type': 'text/plain'})
        try:
            with fetch(request, timeout=12) as response:
                value = json.loads(response.read(1024))['count']
                if type(value) is not int or value < 1:
                    raise ValueError('Invalid count')
            last_count = value
        except (OSError, ValueError, KeyError, TypeError):
            last_count = None
        next_attempt = time.monotonic() + (45 if last_count is not None else 20)
        return last_count
