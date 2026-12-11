import argparse
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import errno
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from unicodedata import normalize
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
import webbrowser
import presence
import guide
import shared
import updater
import weekly
from xml.etree import ElementTree


FEEDS = {
    '사건·사고': 'https://www.boannews.com/rss/S1N2.xml',
    '공공·정책': 'https://www.boannews.com/rss/S1N3.xml',
}
NEWS_FEEDS = {
    '연합뉴스': 'https://www.yna.co.kr/rss/news.xml',
    '한국경제': 'https://www.hankyung.com/feed/it',
    'SBS': 'https://news.sbs.co.kr/news/SectionRssFeed.do?sectionId=02&plink=RSSREADER',
}
SECURITY_FEEDS = {
    '데일리시큐': 'https://www.dailysecu.com/rss/allArticle.xml',
    '전자신문': 'https://rss.etnews.com/04045.xml',
}
SPECIALIST = '보안 전문 보도'
MAINSTREAM = '주요 언론'
CATEGORIES = (*FEEDS, SPECIALIST, MAINSTREAM)
SECURITY_TERMS = (
    '해킹', '해커', '랜섬웨어', '피싱', '디도스', 'ddos', '악성코드', '악성앱',
    '사이버공격', '사이버위협', '사이버보안', '정보보안', '정보보호', '보안취약점', '보안규제',
    '정보유출', '데이터유출', '개인정보보호', '개인정보털',
    '정보탈취', '계정탈취', '인증우회', '제로데이',
)
HOST = '127.0.0.1'
PORT = 8765
APP_URL = f'http://{HOST}:{PORT}/'
DB_PATH = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'IssueCollector' / 'issues.db'
STATIC_PATH = Path(__file__).resolve().parent / 'static'
STATIC_FILES = {
    '/static/presence.js': 'text/javascript',
    '/static/archive-station.webp': 'image/webp',
    '/static/audit.css': 'text/css',
    '/static/archive.css': 'text/css',
    '/static/skins.css': 'text/css',
    '/static/station.js': 'text/javascript',
    '/static/hangar.js': 'text/javascript',
    '/static/hex-field.js': 'text/javascript',
    '/static/login-return.js': 'text/javascript',
    '/static/model-deck.js': 'text/javascript',
    '/static/skins.js': 'text/javascript',
    '/static/tour.js': 'text/javascript',
    '/static/orbit.js': 'text/javascript',
    '/static/visitors.js': 'text/javascript',
    '/static/three.module.min.js': 'text/javascript',
    '/static/three.core.min.js': 'text/javascript',
}
FEED_LIMIT = 2 * 1024 * 1024
SEOUL = timezone(timedelta(hours=9))
EMPTY_BASELINE = '1970-01-01T00:00:00.000000+00:00'
UPDATE_STATUS = '프로그램 업데이트'


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    with db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS articles (
                url TEXT PRIMARY KEY, title TEXT NOT NULL, publisher TEXT NOT NULL,
                published TEXT NOT NULL, first_collected TEXT
            );
            CREATE TABLE IF NOT EXISTS categories (
                url TEXT NOT NULL, category TEXT NOT NULL, PRIMARY KEY (url, category)
            );
            CREATE TABLE IF NOT EXISTS feed_status (
                category TEXT PRIMARY KEY, last_success TEXT, last_error TEXT
            );
            CREATE TABLE IF NOT EXISTS visit_state (
                id INTEGER PRIMARY KEY CHECK (id = 1), baseline TEXT NOT NULL, opened_at TEXT NOT NULL
            );
        ''')
        if 'first_collected' not in {column['name'] for column in db.execute('PRAGMA table_info(articles)')}:
            db.execute('BEGIN IMMEDIATE')
            if 'first_collected' not in {column['name'] for column in db.execute('PRAGMA table_info(articles)')}:
                db.execute('ALTER TABLE articles ADD COLUMN first_collected TEXT')
        weekly.initialize(db)
        if path == DB_PATH:
            weekly.import_archive_editions(db)
    return db


def fetch(url):
    request = Request(url, headers={'User-Agent': f'IssueCollector/{updater.VERSION} (desktop RSS reader)'})
    with urlopen(request, timeout=15) as response:
        body = response.read(FEED_LIMIT + 1)
    if len(body) > FEED_LIMIT:
        raise ValueError('RSS 크기 제한 초과')
    return body


def timestamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec='seconds')


def record_visit(db, through=None):
    with db:
        db.execute('BEGIN IMMEDIATE')
        now = datetime.now(timezone.utc).isoformat(timespec='microseconds')
        if through is None:
            db.execute('''
                INSERT INTO visit_state VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET baseline = max(baseline, opened_at), opened_at = excluded.opened_at
            ''', (now, now))
        else:
            through = min(through, now)
            db.execute('''
                INSERT INTO visit_state VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET baseline = max(baseline, excluded.baseline)
            ''', (through, through))


def parse_feed(body, publisher, filter_security):
    root = ElementTree.fromstring(body)
    channel = root.find('channel')
    if root.tag != 'rss' or channel is None:
        raise ValueError('RSS 채널을 찾을 수 없습니다')

    for item in channel.findall('item'):
        title = item.findtext('title', '').strip()
        if filter_security:
            normalized_title = ''.join(normalize('NFKC', title).casefold().split())
            if not any(term in normalized_title for term in SECURITY_TERMS):
                continue
        url = item.findtext('link', '').strip()
        parsed_url = urlsplit(url)
        if not title or parsed_url.scheme not in ('http', 'https') or not parsed_url.hostname:
            raise ValueError('RSS 기사 제목 또는 원문 주소 오류')
        pubdate = item.findtext('pubDate', '').strip()
        published = ''
        if pubdate:
            try:
                date = datetime.fromisoformat(pubdate)
            except ValueError:
                date = parsedate_to_datetime(pubdate)
            published = timestamp(date if date.tzinfo else date.replace(tzinfo=SEOUL))
        yield url, title, publisher, published, weekly.excerpt(item)


def collect(db, fetch_feed=fetch):
    success = True
    feeds = [(category, category, '보안뉴스', address) for category, address in FEEDS.items()]
    feeds.extend((publisher, MAINSTREAM, publisher, address) for publisher, address in NEWS_FEEDS.items())
    feeds.extend((publisher, SPECIALIST, publisher, address) for publisher, address in SECURITY_FEEDS.items())
    for source, category, publisher, address in feeds:
        try:
            rows = list(parse_feed(fetch_feed(address), publisher, category == MAINSTREAM))
        except (OSError, ValueError, ElementTree.ParseError) as error:
            with db:
                db.execute('''
                    INSERT INTO feed_status (category, last_error) VALUES (?, ?)
                    ON CONFLICT(category) DO UPDATE SET last_error = excluded.last_error
                ''', (source, str(error)[:400]))
            success = False
            continue

        with db:
            db.execute('BEGIN IMMEDIATE')
            collected = datetime.now(timezone.utc).isoformat(timespec='microseconds')
            db.executemany('''
                INSERT INTO articles (url, title, publisher, published, first_collected) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET title = excluded.title, publisher = excluded.publisher,
                    published = coalesce(nullif(excluded.published, ''), articles.published)
            ''', [(*row[:4], collected) for row in rows])
            db.executemany('INSERT OR REPLACE INTO excerpts VALUES (?, ?)',
                           [(row[0],row[4]) for row in rows if row[4]])
            db.executemany('''
                INSERT INTO categories VALUES (?, ?) ON CONFLICT(url, category) DO NOTHING
            ''', [(row[0], category) for row in rows])
            db.execute('''
                INSERT INTO feed_status VALUES (?, ?, NULL)
                ON CONFLICT(category) DO UPDATE SET last_success = excluded.last_success, last_error = NULL
            ''', (source, timestamp(datetime.now(timezone.utc))))
    return success


def show_time(value):
    if not value:
        return '—'
    return datetime.fromisoformat(value).astimezone(SEOUL).strftime('%Y-%m-%d %H:%M')


WEEKDAYS = '월화수목금토일'


def article_day(published):
    return datetime.fromisoformat(published).astimezone(SEOUL).date() if published else None


def day_label(day):
    if not day:
        return '날짜 없음'
    today = datetime.now(SEOUL).date()
    name = f'{day.month}월 {day.day}일 ({WEEKDAYS[day.weekday()]})'
    return f'오늘 · {name}' if day == today else f'어제 · {name}' if day == today - timedelta(days=1) else name


def render(db, category, new_only=False, week=''):
    statuses = {row['category']: row for row in db.execute('SELECT * FROM feed_status')}
    counts = {'success': 0, 'failure': 0, 'pending': 0}
    status_text = []
    filters = []
    for name in ('', *CATEGORIES):
        active = ' aria-current="page"' if name == category else ''
        query = urlencode({'category': name, 'new': '1'} if new_only else {'category': name})
        filters.append(f'<a href="/?{escape(query)}"{active}>{name or "전체"}</a>')
    for name in (*FEEDS, *SECURITY_FEEDS, *NEWS_FEEDS):
        status = statuses.get(name)
        if not status:
            state, description = 'pending', '수집 대기'
        elif status['last_error']:
            state, description = 'failure', f'최근 수집 실패 · {escape(status["last_error"])}'
        else:
            state, description = 'success', '수집 성공'
        counts[state] += 1
        label = f'보안뉴스 {name}' if name in FEEDS else name
        last_success = f'<time datetime="{status["last_success"]}">최근 성공 {show_time(status["last_success"])}</time>' if status and status['last_success'] else ''
        status_text.append(f'<li><strong>{label}</strong><span class="{state}">{description}</span>{last_success}</li>')
    status_summary = ''.join(
        f'<span class="{state}">{label} {counts[state]}</span>'
        for state, label in (('failure', '실패'), ('pending', '대기')) if counts[state]
    )

    articles = db.execute('''
        SELECT a.*, coalesce(a.first_collected > visit_state.baseline, 0) AS is_new,
               group_concat(c.category, ' · ') AS labels
        FROM articles a JOIN categories c ON a.url = c.url
        LEFT JOIN visit_state ON visit_state.id = 1
        WHERE ? = '' OR EXISTS (
            SELECT 1 FROM categories f WHERE f.url = a.url AND f.category = ?
        )
        GROUP BY a.url ORDER BY a.published DESC, a.url
    ''', (category, category)).fetchall()
    fresh = [row for row in articles if row['is_new']]
    new_count = len(fresh)
    new_url = escape('/?' + urlencode({'category': category, 'new': '0' if new_only else '1'}))
    toggle = '모든 기사 보기' if new_only else '새 기사만 보기'
    confirm = ''
    if not category and (not new_only or new_count):
        through = max((row['first_collected'] for row in articles if row['first_collected']), default=EMPTY_BASELINE)
        action = '/confirm?' + urlencode({'through': through})
        confirm = f'<form method="post" action="{action}"><button type="submit">여기까지 확인</button></form>'
    lead = '<p class="brief-empty">지난 방문 이후 새 소식이 없습니다.</p>'
    # The list shows one week: by default the 7 days up to the newest article (so a PC that was off still sees a
    # full week), or a chosen past week. New-since-last-visit articles always stay visible in the default view.
    days = {row['url']: article_day(row['published']) for row in articles}
    newest = max((day for day in days.values() if day), default=None)
    if week:
        first, last = date.fromisoformat(week), date.fromisoformat(week) + timedelta(days=6)
    else:
        last = newest
        first = newest - timedelta(days=6) if newest else None
    groups = {}
    for row in articles:
        day = days[row['url']]
        in_week = bool(day and first and first <= day <= last)
        if new_only:
            if not row['is_new']:
                continue
        elif not (in_week or (row['is_new'] and not week)):
            continue
        badge = '<span class="new-badge">새 기사</span> ' if row['is_new'] else ''
        title = f'''{badge}<a href="{escape(row['url'])}" target="_blank" rel="noopener noreferrer">{escape(row['title'])}</a>'''
        published = f'<time datetime="{row["published"]}">{show_time(row["published"])}</time>' if row['published'] else ''
        category_label = f'<div class="article-category">{escape(row["labels"])}</div>'
        meta = f'''<div class="article-meta"><span>{escape(row['publisher'])}</span>{published}</div>'''
        if fresh and row['url'] == fresh[0]['url']:
            lead = f'<article class="lead"><div>{category_label}<h3>{title}</h3></div>{meta}</article>'
        else:
            groups.setdefault(day, []).append(f'<li><div>{category_label}<div class="row-title">{title}</div></div>{meta}</li>')
    sections = []
    for day in sorted(groups, key=lambda d: d or date.min, reverse=True):
        items = groups[day]
        sections.append(f'<h3 class="day-heading">{day_label(day)}<span>{len(items)}건</span></h3><ul class="articles">{"".join(items)}</ul>')
    heading = '기사 목록'
    if week:
        back = escape('/?' + urlencode({'category': category}))
        heading = f'{first.month}/{first.day} – {last.month}/{last.day} 기사 <a class="list-back" href="{back}">← 최근 기사</a>'
    if sections:
        contents = f'<h2 class="list-heading">{heading}</h2>' + ''.join(sections)
    elif not articles and not new_only:
        contents = '<p class="list-empty">이 분야에 수집된 기사가 없습니다.</p>'
    else:
        contents = f'<h2 class="list-heading">{heading}</h2><p class="list-empty">이 기간에 수집된 기사가 없습니다.</p>' if week else ''
    if not new_only and first:
        # Every week that starts before the list shown, counted whole so the number matches what opens.
        weeks = {}
        for day in days.values():
            if day:
                monday = day - timedelta(days=day.weekday())
                weeks[monday] = weeks.get(monday, 0) + 1
        older = {m: n for m, n in weeks.items() if (m != first if week else m < first)}
        if older:
            links = ''.join(f'<a href="{escape("/?" + urlencode({"category": category, "week": m.isoformat()}))}"'
                            + (' aria-current="page"' if week == m.isoformat() else '')
                            + f'>{m.month}/{m.day} 주 <span>{n}건</span></a>'
                            for m, n in sorted(older.items(), reverse=True))
            contents += f'<nav class="older-weeks" aria-label="지난 기사"><h2 class="list-heading">지난 기사</h2>{links}</nav>'
    publisher_counts = db.execute('SELECT publisher, count(*) FROM articles GROUP BY publisher ORDER BY count(*) DESC, publisher').fetchall()
    total = sum(count for _, count in publisher_counts)
    distribution = ''.join(
        f'<li><span>{escape(name)}</span><b>{count}</b><meter min="0" max="{total}" value="{count}" aria-label="{escape(name)} 기사 수"></meter></li>'
        for name, count in publisher_counts
    )
    update = statuses.get(UPDATE_STATUS)
    update_note = f'<span class="failure">업데이트 실패 · {escape(update["last_error"])}</span>' if update and update['last_error'] else ''
    program_status = f'<li><strong>프로그램</strong><span>v{updater.VERSION}</span>{update_note}</li>'
    shared_row = statuses.get(shared.STATUS)
    if shared_row and shared_row['last_error']:
        program_status += f'<li><strong>{shared.STATUS}</strong><span class="failure">받기 실패 · {escape(shared_row["last_error"])}</span></li>'
    last_sync = max((row['last_success'] or '' for name, row in statuses.items() if name not in (UPDATE_STATUS, shared.STATUS)), default='')
    return f'''<!doctype html>
<html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>보안 브리핑</title>
<link rel="stylesheet" href="/static/skins.css">
<script src="/static/skins.js"></script><script defer src="/static/hex-field.js"></script>
<script defer src="/static/tour.js"></script>
<script defer src="/static/visitors.js"></script>
<style>
:root{{color-scheme:light;--paper:#f8f5ed;--ink:#222923;--muted:#535b52;--line:#d2ccbe;--teal:#145b50;--panel:#eeefe4;--serif:"Batang","바탕","Noto Serif CJK KR",serif}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.55 "Malgun Gothic","Apple SD Gothic Neo",sans-serif;overflow-wrap:anywhere}}
main{{max-width:66rem;margin:auto;padding:clamp(1.25rem,5vw,4.25rem) clamp(1rem,5vw,3rem) 3rem}}
h1,h2,h3,p,ul{{margin:0}}
a{{color:inherit;text-decoration-thickness:1px;text-underline-offset:.2em}}
a:focus-visible,button:focus-visible,summary:focus-visible{{outline:2px solid var(--teal);outline-offset:4px}}
.masthead{{border-top:4px solid var(--ink);border-bottom:1px solid var(--ink);padding:1.4rem 0 .9rem}}
.masthead h1{{font:700 clamp(2.8rem,8vw,5rem)/1.05 var(--serif);letter-spacing:-.07em;margin-bottom:.55rem}}
summary{{width:fit-content;max-width:100%;margin-left:auto;cursor:pointer;color:var(--muted);font-size:.85rem;font-weight:700}}
summary span{{margin-left:.45rem}}
.status-list{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));gap:.75rem 1rem;list-style:none;padding:.9rem 0 0;margin-top:.8rem;border-top:1px solid var(--line);font-size:.8rem}}
.status-list strong,.status-list span,.status-list time{{display:block}}
.status-list time,.pending{{color:var(--muted)}} .success{{color:var(--teal)}} .failure{{color:#952e26}}
nav{{display:flex;flex-wrap:wrap;gap:.25rem 1.05rem;margin:1rem 0 1.4rem;border-bottom:1px solid var(--line)}}
nav a{{font-weight:650;text-decoration:none;color:var(--muted);padding:.45rem .1rem;border-bottom:2px solid transparent}}
nav a[aria-current],nav a:hover{{color:var(--teal);border-color:var(--teal)}}
.brief{{background:var(--panel);border-left:4px solid var(--teal);padding:clamp(.85rem,3vw,1.4rem);margin-bottom:1.65rem}}
.brief-top,.visit{{display:flex;align-items:center;flex-wrap:wrap;gap:.55rem 1rem}}
.brief-top{{justify-content:space-between}}
.brief h2{{font-size:1rem;color:var(--teal)}}
.visit{{font-size:.85rem;color:var(--teal)}}
.visit button{{font:inherit;padding:.3rem .55rem;border:1px solid var(--teal);border-radius:.2rem;background:transparent;color:inherit;cursor:pointer}}
.visit button:hover{{background:#deebe2}}
.brief-empty{{color:var(--muted);font-size:.9rem;margin-top:.3rem}}
.lead{{margin-top:1rem}}
.lead,.articles li{{display:grid;grid-template-columns:minmax(0,1fr) max-content;align-items:start;gap:clamp(.65rem,2vw,1.4rem)}}
.lead h3{{font:700 clamp(1.45rem,3.3vw,2.3rem)/1.35 var(--serif);letter-spacing:-.025em}}
.lead a,.row-title a{{text-decoration:none}}
.lead a:hover,.row-title a:hover{{color:var(--teal);text-decoration:underline}}
.new-badge{{display:inline-block;background:#d7e9df;color:var(--teal);font:700 .73rem/1.45 "Malgun Gothic",sans-serif;letter-spacing:0;vertical-align:middle;padding:.15rem .4rem;white-space:nowrap}}
.article-category,.article-meta{{color:var(--muted);font-size:.8rem}}
.article-category{{margin-bottom:.15rem}}
.article-meta{{display:grid;text-align:right;justify-items:end;gap:.15rem}}
.article-meta time{{font-variant-numeric:tabular-nums;white-space:nowrap}}
.list-heading{{font-size:.9rem;border-bottom:1px solid var(--ink);padding-bottom:.45rem}}
.articles{{list-style:none;padding:0}}
.articles li{{padding:.85rem 0;border-bottom:1px solid var(--line)}}
.row-title{{font-weight:700}}
.list-empty{{color:var(--muted);font-size:.9rem}}
@media(max-width:44rem){{
    summary{{margin-left:0}}
}}
</style>
<main><header class="masthead">
<div class="sf-brand sf-only" aria-hidden="true"><i></i>EVENT HORIZON</div>
<div class="skin-switch" role="group" aria-label="화면 설정 및 안내" hidden>
<button type="button" id="tour-start" aria-haspopup="dialog">사용 안내</button>
<a href="/help">도움말</a>
<span role="group" aria-label="화면 테마">
<button type="button" data-skin-option="briefing" aria-pressed="true">신문</button>
<button type="button" data-skin-option="sf" aria-pressed="false">SF</button></span></div>
<h1>보안 브리핑</h1>
<details><summary>수집 상태 {counts['success']}/{len(status_text)}{status_summary}</summary>
<ul class="status-list">{''.join(status_text)}{program_status}</ul></details></header>
<div class="home-rail">
<nav class="weekly-destinations" aria-label="주간 브리핑과 심사 참고자료">
<a href="/archive"><strong>요약 서고</strong><small>한 주의 주요 뉴스와 출처</small></a>
<a href="/skills"><strong>심사 참고자료</strong><small>사례별 인터뷰 질문과 증적 확인법</small></a>
</nav>
<aside class="scope sf-only" aria-label="우주 비행 시각화와 수집 기록">
<div class="instrument"><span>광학 관측창</span><span>VIS / SIM</span></div>
<div class="viewport"><div class="orbit" aria-hidden="true"></div><i class="reticle" aria-hidden="true"></i>
<div class="scope-caption"><small>FLIGHT SIMULATION</small><strong>항해 관측창</strong></div></div>
<div class="readout"><span>최근 수집 <b>{show_time(last_sync)}</b></span><span>누적 기사 <b>{total:,} 건</b></span></div>
</aside></div>
<div class="feed-column">
<nav aria-label="분야 필터">{''.join(filters)}</nav>
<section class="brief" aria-labelledby="new-heading"><div class="brief-top"><h2 id="new-heading">지난번 이후 새 기사 {new_count}건</h2>
<div class="visit"><a href="{new_url}">{toggle}</a>{confirm}</div></div>{lead}</section>
{contents}</div>
<aside class="channels sf-only" aria-label="수집 채널 현황"><div class="instrument"><span>수집 채널</span><span>{counts['success']:02d} / {len(status_text):02d}</span></div>
<ul class="channel-list">{''.join(status_text)}</ul><div class="instrument"><span>언론사별 보관 기사</span></div><ul class="distribution">{distribution}</ul></aside>
</main>
<dialog id="tour" aria-labelledby="tour-title" aria-describedby="tour-copy">
<div class="tour-ring" aria-hidden="true"></div>
<section class="tour-card"><div class="tour-head"><span id="tour-count"></span><button type="button" id="tour-stop">닫기</button></div>
<div aria-live="polite" aria-atomic="true"><h2 id="tour-title"></h2><p id="tour-copy"></p></div>
<div class="tour-actions"><button type="button" id="tour-prev">이전</button><button type="button" id="tour-next" autofocus>다음</button></div>
</section></dialog></html>'''


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host') != f'{HOST}:{self.server.server_port}':
            self.send_error(403)
            return
        path = urlsplit(self.path)
        if path.path in STATIC_FILES:
            self.serve_asset(path.path)
            return
        if path.path not in ('/', '/archive','/skills','/settings','/help'):
            self.send_error(404)
            return
        query = parse_qs(path.query)
        category = query.get('category', [''])[0]
        week = query.get('week', [''])[0]
        try:
            if week and date.fromisoformat(week).weekday():
                raise ValueError()
        except ValueError:
            self.send_error(400)
            return
        if category and category not in CATEGORIES:
            self.send_error(400)
            return
        with closing(connect(self.server.db_path)) as db:
            if path.path == '/help':
                body = guide.page(updater.VERSION).encode()
            elif path.path == '/settings':
                body = weekly.settings(db,query.get('notice',[''])[0][:300]).encode()
            elif path.path in ('/archive','/skills'):
                body = weekly.archive(db, query.get('week',[''])[0], query.get('notice', [''])[0][:300],skills=path.path=='/skills').encode()
            else:
                body = render(db, category, query.get('new') == ['1'], week).encode()
        body = body.replace(b'</html>', b'<script defer src="/static/presence.js"></script></html>', 1)
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Issue-Collector', '1')
        self.send_header('Content-Security-Policy', "default-src 'none'; connect-src 'self'; img-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def serve_asset(self, path):
        try:
            body = (STATIC_PATH / path.rsplit('/', 1)[1]).read_bytes()
        except FileNotFoundError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', STATIC_FILES[path] if STATIC_FILES[path].startswith('image/') else STATIC_FILES[path] + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        host = f'{HOST}:{self.server.server_port}'
        if self.headers.get('Host') != host or self.headers.get('Origin') != f'http://{host}':
            self.send_error(403)
            return
        path = urlsplit(self.path)
        if path.path == '/presence':
            with closing(sqlite3.connect(self.server.db_path)) as db:
                count = presence.heartbeat(db)
            body = str(count).encode() if count is not None else b''
            self.send_response(200 if count is not None else 503)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.path.startswith('/weekly/'):
            parts = path.path.strip('/').split('/')
            fields = {}
            if path.path in ('/weekly/preferences','/weekly/generate'):
                try:
                    size = int(self.headers.get('Content-Length','0'))
                    if not 0 <= size <= 2048:
                        raise ValueError()
                    fields = parse_qs(self.rfile.read(size).decode(),keep_blank_values=True,max_num_fields=5)
                except ValueError:
                    self.send_error(400)
                    return
                if path.path == '/weekly/preferences':
                    parts = ['weekly','preferences','codex']
                else:
                    parts = ['weekly','generate',fields.get('provider',[''])[0]]
            if len(parts) != 3 or parts[1] not in ('install','login','logout','preferences','generate','auto','off') or parts[2] not in weekly.NAMES:
                self.send_error(404)
                return
            _, action, provider = parts
            with closing(connect(self.server.db_path)) as db:
                try:
                    if action == 'install':
                        try:
                            weekly.cli(provider)
                        except ValueError:
                            try:
                                weekly.cli_setup.install(provider)
                            except (OSError, subprocess.SubprocessError) as error:
                                raise ValueError('설치하지 못했습니다. 인터넷 연결과 디스크 공간을 확인하고 설치를 다시 누르세요.') from error
                        notice = '설치되었습니다. 로그인 버튼을 누르세요.'
                    elif action == 'login':
                        if provider == 'codex' and weekly.account_state(provider) == '로그인됨':
                            notice = '이미 ChatGPT에 연결되어 있습니다. 브리핑을 생성할 수 있습니다.'
                        else:
                            weekly.account_login(provider)
                            notice = '공식 CLI 창에서 계정 로그인을 완료한 뒤 이 화면으로 돌아오세요.'
                    elif action == 'preferences':
                        weekly.save_models(db,fields)
                        notice = '설정을 저장했습니다.'
                    elif action == 'logout':
                        weekly.account_login(provider,logout=True)
                        notice = 'ChatGPT에서 로그아웃했습니다.' if provider == 'codex' else 'Gemini CLI에 로그아웃을 요청했습니다. 열린 터미널에서 결과를 확인하세요.'
                    elif action in ('auto','off'):
                        weekly.preference(db, provider if action == 'auto' else '')
                        notice = '주간 자동 생성 설정을 저장했습니다.'
                    else:
                        latest, _ = weekly.period()
                        week = fields.get('week',[str(latest.date())])[0]
                        start = datetime.fromisoformat(week).replace(tzinfo=weekly.KST)
                        if week != str(start.date()) or start.weekday() or start > latest:
                            raise ValueError('완료된 주차를 선택하세요.')
                        replace = fields.get('replace') == ['1']
                        created = weekly.generate(db,provider,start,start+timedelta(days=7),replace)
                        if created:
                            shared.publish(db)
                        notice = ('브리핑을 새로 만들었습니다.' if replace else '브리핑이 준비되었습니다.') if created else '이 주차는 이미 작성되어 기존 문서를 그대로 표시합니다. 새로 만들려면 다시 만들기를 누르세요.'
                except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
                    notice = str(error) if isinstance(error,ValueError) else 'CLI를 실행하지 못했습니다. 설치 상태와 로그인, 연결을 확인하세요.'
            params = {'notice': notice[:300]}
            if action == 'generate' and fields.get('week'):
                params['week'] = fields['week'][0]
            if action in ('login','logout'):
                params['auth'] = provider
            self.send_response(303)
            target = ('/skills' if fields.get('view') == ['/skills'] else '/archive') if action == 'generate' else '/settings'
            self.send_header('Location', target + '?' + urlencode(params))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            return
        if path.path in ('/settings/mode', '/shared/now'):
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 <= size <= 256:
                    raise ValueError()
                fields = parse_qs(self.rfile.read(size).decode(), max_num_fields=2)
            except ValueError:
                self.send_error(400)
                return
            with closing(connect(self.server.db_path)) as db:
                try:
                    if path.path == '/settings/mode':
                        shared.set_mode(db, fields.get('mode', [''])[0])
                    mode = shared.mode(db)
                    if mode == 'publish':
                        shared.publish(db, force=True)
                        error = shared.state(db)['error']
                        weeks = len(shared.published_weeks(db))
                        notice = f'업로드하지 못했습니다. {error}' if error else f'공용 브리핑 {weeks}주치를 GitHub에 올렸습니다. 다른 분들 앱이 30분 안에 받아 갑니다.'
                    else:
                        changed = shared.receive(db)
                        status = db.execute('SELECT last_error FROM feed_status WHERE category=?', (shared.STATUS,)).fetchone()
                        weeks = len(shared.received_weeks(db))
                        if status and status['last_error']:
                            notice = f'공용 브리핑을 받지 못했습니다. {status["last_error"]}'
                        else:
                            notice = f'공용 브리핑 {weeks}주치를 받아 두었습니다' + (f' (새로 받거나 바뀐 주 {changed}개).' if changed else '.')
                        if path.path == '/settings/mode' and mode == 'ai':
                            notice = 'AI로 직접 만들기로 바꿨습니다. 아래에서 계정을 연결하세요. ' + notice
                except ValueError as failure:
                    notice = str(failure)
            self.send_response(303)
            self.send_header('Location', '/settings?' + urlencode({'notice': notice[:300]}) + '#mode')
            self.end_headers()
            return
        if path.path == '/shutdown':
            self.send_response(204)
            self.send_header('X-Issue-Collector','1')
            self.end_headers()
            self.server.shutdown()
            return
        if path.path == '/visit':
            with closing(connect(self.server.db_path)) as db:
                record_visit(db)
            self.send_response(204)
            self.send_header('X-Issue-Collector', '1')
            self.end_headers()
            return
        if path.path != '/confirm':
            self.send_error(404)
            return
        through = parse_qs(path.query).get('through', [''])[0]
        try:
            date = datetime.fromisoformat(through)
            if date.utcoffset() != timedelta(0) or date.isoformat(timespec='microseconds') != through:
                raise ValueError
        except ValueError:
            self.send_error(400)
            return
        with closing(connect(self.server.db_path)) as db:
            record_visit(db, through)
        self.send_response(303)
        self.send_header('Location', '/')
        self.end_headers()

    def log_message(self, format, *args):
        pass


class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        if os.name == 'nt':
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def check_update(db, root=None, prepare=updater.prepare, launch=updater.launch):
    root = root or updater.installed_root()
    if not root:
        return  # dev checkout: never touch the installed copy
    try:
        target = prepare(root)
        if target:
            launch(target)
        error = None
    except (OSError, ValueError, KeyError) as failure:
        error = str(failure)[:400] or type(failure).__name__
    with db:
        db.execute('''
            INSERT INTO feed_status VALUES (?, ?, ?)
            ON CONFLICT(category) DO UPDATE SET last_success = coalesce(excluded.last_success, last_success), last_error = excluded.last_error
        ''', (UPDATE_STATUS, None if error else timestamp(datetime.now(timezone.utc)), error))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('collect', 'open', 'serve'))
    parser.add_argument('--db', default=DB_PATH, type=Path)
    args = parser.parse_args()
    if args.command == 'collect':
        with closing(connect(args.db)) as db:
            ok = collect(db)
            weekly.automatic(db)
            shared.publish(db)
            shared.receive(db)
            check_update(db)
            return 0 if ok else 1

    try:
        server = LocalServer((HOST, PORT), Handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE and getattr(error, 'winerror', None) not in (10013, 10048):
            raise
        if args.command == 'serve':
            return 0
        try:
            visit = Request(APP_URL + 'visit', data=b'', headers={'Origin': APP_URL.rstrip('/')}, method='POST')
            with urlopen(visit, timeout=2) as response:
                already_running = response.status == 204 and response.headers.get('X-Issue-Collector') == '1'
        except OSError:
            already_running = False
        if not already_running:
            if os.name == 'nt':
                import ctypes
                ctypes.windll.user32.MessageBoxW(None, '8765 포트가 사용 중입니다. 해당 프로그램을 닫은 뒤 다시 열어 주세요.', '보안 이슈 수집기', 0x10)
            return 1
        webbrowser.open(APP_URL)
        return 0

    with server:
        server.db_path = args.db
        if args.command == 'open':
            with closing(connect(args.db)) as db:
                record_visit(db)
            webbrowser.open(APP_URL)
        server.serve_forever()


if __name__ == '__main__':
    sys.exit(main())
