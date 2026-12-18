"""Shared weekly briefings: one PC with AI publishes its reports, everyone else downloads them.

The file lives on a pre-release named 'briefings' so it never becomes the app's 'latest' download.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import audit_report
import updater
import weekly

SHARED = 'shared'
LABEL = '공용'
TAG = 'briefings'
ASSET = 'shared-briefings.json'
URL = f'{updater.DOWNLOADS}{TAG}/{ASSET}'
PAGE = f'https://github.com/{updater.REPO}/releases/tag/{TAG}'
# How this PC gets weekly briefings: receive only, make with its own AI, or make and publish for everyone.
MODES = ('receive', 'ai', 'publish')
STATUS = '공용 브리핑'
WEEKS = 8
LIMIT = 5 * 1024 * 1024


def initialize(db):
    db.execute('''CREATE TABLE IF NOT EXISTS shared_state(id INTEGER PRIMARY KEY CHECK(id=1),
        publish INTEGER NOT NULL DEFAULT 0, digest TEXT, published TEXT, error TEXT)''')
    if 'mode' not in {c[1] for c in db.execute('PRAGMA table_info(shared_state)')}:
        db.execute('ALTER TABLE shared_state ADD COLUMN mode TEXT')


def state(db):
    initialize(db)
    return db.execute('SELECT * FROM shared_state WHERE id=1').fetchone()


def set_publish(db, on):
    initialize(db)
    with db:
        db.execute('INSERT INTO shared_state(id,publish) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET publish=excluded.publish, digest=NULL',
                   (int(on),))


def mode(db):
    current = state(db)
    if current and current['mode'] in MODES:
        return current['mode']
    if current and current['publish']:
        return 'publish'
    own = db.execute('SELECT 1 FROM weekly_reports WHERE provider<>? LIMIT 1', (SHARED,)).fetchone()
    return 'ai' if own else 'receive'


def set_mode(db, value):
    if value not in MODES or (value == 'publish' and not gh()):
        raise ValueError('선택할 수 없는 방식입니다.')
    set_publish(db, value == 'publish')
    with db:
        db.execute('UPDATE shared_state SET mode=? WHERE id=1', (value,))


def received_weeks(db):
    return [row[0] for row in db.execute('SELECT week FROM weekly_reports WHERE provider=? ORDER BY week DESC', (SHARED,))]


def published_weeks(db):
    return sorted(json.loads(export(db))['weeks'], reverse=True)


def gh():
    return shutil.which('gh')


def export(db):
    """The newest WEEKS weeks of this PC's own reports, one per week (the auto-generate AI first)."""
    setting = db.execute('SELECT provider FROM weekly_settings WHERE id=1').fetchone()
    order = [p for p in ((setting['provider'] if setting else ''), 'codex', 'gemini') if p in weekly.NAMES]
    weeks = {}
    for row in db.execute('SELECT week,provider,body,sources FROM weekly_reports WHERE provider<>? ORDER BY week DESC', (SHARED,)):
        doc = audit_report.unpack(row['body'])
        if not doc or not doc.get('news'):
            continue
        current = weeks.get(row['week'])
        if current is None or order.index(row['provider']) < order.index(current['provider']):
            weeks[row['week']] = dict(provider=row['provider'], body=row['body'], sources=json.loads(row['sources']))
    chosen = dict(sorted(weeks.items(), reverse=True)[:WEEKS])
    return json.dumps({'format': 1, 'weeks': chosen}, ensure_ascii=False, sort_keys=True).encode()


def publish(db, run=subprocess.run, force=False):
    """Upload when the exported reports changed (or always with force). Returns True when something was uploaded."""
    current = state(db)
    if not current or not current['publish']:
        return False
    payload = export(db)
    digest = hashlib.sha256(payload).hexdigest()
    if digest == current['digest'] and not force:
        return False
    program = gh()
    error = None
    try:
        if not program:
            raise ValueError('GitHub CLI(gh)가 없습니다.')
        with TemporaryDirectory() as folder:
            path = Path(folder) / ASSET
            path.write_bytes(payload)
            flags = dict(capture_output=True, timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            repo = ['-R', updater.REPO]
            upload = run([program, 'release', 'upload', TAG, str(path), '--clobber', *repo], **flags)
            if upload.returncode:
                # First publish: create the pre-release that holds the file.
                created = run([program, 'release', 'create', TAG, str(path), '--prerelease', *repo,
                               '--title', '공용 주간 브리핑', '--notes', '보안 이슈 수집기가 자동으로 받아 가는 공용 주간 브리핑 파일입니다. 직접 내려받지 않아도 됩니다.'], **flags)
                if created.returncode:
                    raise ValueError('업로드하지 못했습니다. gh 로그인 상태를 확인하세요.')
    except (OSError, ValueError, subprocess.SubprocessError) as failure:
        error = str(failure)[:300] or type(failure).__name__
    with db:
        if error:
            db.execute('UPDATE shared_state SET error=? WHERE id=1', (error,))
        else:
            db.execute('UPDATE shared_state SET digest=?, published=?, error=NULL WHERE id=1',
                       (digest, datetime.now(timezone.utc).isoformat(timespec='seconds')))
    return error is None


def valid(week, entry):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', week) or datetime.fromisoformat(week).weekday() != 0:
        return False
    if not isinstance(entry, dict) or entry.get('provider') not in weekly.NAMES:
        return False
    body, sources = entry.get('body'), entry.get('sources')
    if not isinstance(body, str) or len(body) > 400_000 or not isinstance(sources, list):
        return False
    doc = audit_report.unpack(body)
    if not doc or not isinstance(doc.get('news'), dict):
        return False
    news = doc['news']
    if any(key in news for key in ('trends', 'policy', 'watch')):
        try:
            audit_report.validate_news(news, {ref['id'] for ref in news['references']})
        except (KeyError, TypeError, ValueError):
            return False
    if not isinstance(doc.get('issues'), list):
        return False
    if any(isinstance(item, dict) and ('branches' in item or 'hypothesis' in item)
           for item in doc.get('issues', [])):
        try:
            audit_report.document(body, sources)
        except (KeyError, TypeError, ValueError):
            return False
    # Links are rendered as href: only plain web addresses may come from the shared file.
    links = [s for s in sources] + list(doc['news'].get('references', []))
    return all(isinstance(s, dict) and type(s.get('id')) is int and isinstance(s.get('title'), str)
               and isinstance(s.get('url'), str) and re.match(r'https?://', s['url']) for s in links)


def receive(db, fetch=updater.get):
    """Store the shared reports as provider 'shared'. Skipped on the publishing PC."""
    current = state(db)
    if current and current['publish']:
        return 0
    error, count = None, 0
    try:
        data = json.loads(fetch(URL, LIMIT))
        weeks = data.get('weeks') if isinstance(data, dict) and data.get('format') == 1 else None
        if not isinstance(weeks, dict):
            raise ValueError('공용 브리핑 형식이 올바르지 않습니다.')
        with db:
            for week, entry in weeks.items():
                if not valid(week, entry):
                    continue
                sources = json.dumps(entry['sources'], ensure_ascii=False)
                saved = db.execute('SELECT body,sources FROM weekly_reports WHERE week=? AND provider=?', (week, SHARED)).fetchone()
                if saved and saved['body'] == entry['body'] and saved['sources'] == sources:
                    continue
                db.execute('INSERT OR REPLACE INTO weekly_reports VALUES(?,?,?,?)', (week, SHARED, entry['body'], sources))
                db.execute('INSERT OR REPLACE INTO report_models VALUES(?,?,?)', (week, SHARED, entry['provider']))
                count += 1
    except (OSError, ValueError, KeyError, TypeError) as failure:
        # Before anyone publishes, the file does not exist yet: that is not an error to show.
        error = None if getattr(failure, 'code', None) == 404 else (str(failure)[:300] or type(failure).__name__)
    with db:
        db.execute('''INSERT INTO feed_status VALUES (?, ?, ?)
            ON CONFLICT(category) DO UPDATE SET last_success = coalesce(excluded.last_success, last_success), last_error = excluded.last_error''',
                   (STATUS, None if error else datetime.now(timezone.utc).isoformat(timespec='seconds'), error))
    return count
