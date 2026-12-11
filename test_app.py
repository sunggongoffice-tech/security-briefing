from contextlib import closing
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app import CATEGORIES, FEEDS, HOST, Handler, LocalServer, MAINSTREAM, NEWS_FEEDS, collect, connect, main, record_visit, render


def feed(title, published='2026-11-29 13:55:00'):
    return f'''<rss><channel><item><title>{title}</title>
    <link>https://www.boannews.com/example</link>
    <pubDate>{published}</pubDate></item></channel></rss>'''.encode()


class CollectorTest(unittest.TestCase):
    def test_collection_and_browser(self):
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'test.db')) as db:
            self.assertTrue(collect(db, lambda _: feed('처음 제목')))
            self.assertTrue(collect(db, lambda _: feed('수정 &amp; 최신')))
            articles = db.execute('SELECT title, published FROM articles').fetchall()
            self.assertEqual([tuple(row) for row in articles], [('수정 & 최신', '2026-11-29T04:55:00+00:00')])
            self.assertEqual(db.execute('SELECT count(*) FROM categories').fetchone()[0], 3)  # 사건·사고, 공공·정책, 보안 전문 보도
            success_times = db.execute('SELECT last_success FROM feed_status ORDER BY category').fetchall()

            def broken_feed(url):
                if url == FEEDS['사건·사고']:
                    return b'<html>invalid feed</html>'
                raise TimeoutError('test timeout')

            self.assertFalse(collect(db, broken_feed))
            self.assertEqual(db.execute('SELECT last_success FROM feed_status ORDER BY category').fetchall(), success_times)
            self.assertEqual(db.execute('SELECT count(*) FROM articles').fetchone()[0], 1)

            with LocalServer((HOST, 0), Handler) as server:
                with self.assertRaises(OSError):
                    LocalServer((HOST, server.server_port), Handler)
                server.db_path = Path(directory) / 'test.db'
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    url = f'http://{HOST}:{server.server_port}/'
                    for category in ('', *CATEGORIES):
                        with urlopen(url + '?' + urlencode({'category': category}), timeout=3) as response:
                            self.assertEqual(response.headers['X-Issue-Collector'], '1')
                            self.assertIn("script-src 'self'", response.headers['Content-Security-Policy'])
                            html = response.read().decode()
                        self.assertIn('<h1>보안 브리핑</h1>', html)
                        self.assertIn('aria-label="화면 테마"', html)
                        self.assertIn('src="/static/skins.js"', html)
                        self.assertIn('<details><summary>수집 상태 0/7', html)
                        self.assertIn('지난 방문 이후 새 소식이 없습니다.', html)
                        self.assertEqual(html.count('수정 &amp; 최신'), 0 if category == MAINSTREAM else 1)
                        if category != MAINSTREAM:
                            self.assertIn('2026-11-29 13:55', html)
                        self.assertIn('최근 수집 실패', html)
                    for asset, mime in (
                        ('skins.css', 'text/css'), ('skins.js', 'text/javascript'), ('tour.js', 'text/javascript'),
                        ('orbit.js', 'text/javascript'), ('three.module.min.js', 'text/javascript'),
                        ('three.core.min.js', 'text/javascript'),
                    ):
                        with urlopen(url + 'static/' + asset, timeout=3) as response:
                            self.assertEqual(response.headers.get_content_type(), mime)
                            self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
                            self.assertTrue(response.read())
                    with self.assertRaises(HTTPError) as result:
                        urlopen(url + 'static/../app.py', timeout=3)
                    self.assertEqual(result.exception.code, 404)
                    result.exception.close()
                    with self.assertRaises(HTTPError) as result:
                        urlopen(Request(url, headers={'Host': 'example.com'}), timeout=3)
                    self.assertEqual(result.exception.code, 403)
                    result.exception.close()
                finally:
                    server.shutdown()
                    thread.join()

            def recovered_feed(url):
                if url == FEEDS['사건·사고']:
                    return feed('사건 기사').replace(b'/example', b'/second')
                return feed('복구')

            self.assertTrue(collect(db, recovered_feed))
            self.assertEqual(db.execute('SELECT count(*) FROM feed_status WHERE last_error IS NOT NULL').fetchone()[0], 0)
            self.assertIn('사건 기사', render(db, '사건·사고'))
            self.assertNotIn('사건 기사', render(db, '공공·정책'))

    def test_mainstream_security_selection_and_independent_status(self):
        def news_feed(url):
            if url == NEWS_FEEDS['연합뉴스']:
                return feed('우체국 개인 정보 유출').replace(b'/example', b'/privacy')
            if url == NEWS_FEEDS['한국경제']:
                return feed('마을 명예 보안관 임명').replace(b'/example', b'/sheriff')
            if url == NEWS_FEEDS['SBS']:
                raise TimeoutError('SBS 테스트 오류')
            return feed('보안뉴스 기존 기사')

        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'test.db')) as db:
            self.assertFalse(collect(db, news_feed))
            self.assertFalse(collect(db, news_feed))
            rows = db.execute('SELECT publisher, title FROM articles ORDER BY url').fetchall()
            self.assertEqual([tuple(row) for row in rows], [
                ('전자신문', '보안뉴스 기존 기사'), ('연합뉴스', '우체국 개인 정보 유출'),
            ])
            self.assertEqual(db.execute('SELECT count(*) FROM feed_status WHERE last_error IS NULL').fetchone()[0], 6)
            html = render(db, MAINSTREAM)
            self.assertIn('우체국 개인 정보 유출', html)
            self.assertNotIn('보안뉴스 기존 기사', html)
            self.assertIn('SBS 테스트 오류', html)

    def test_new_articles_across_visits_and_older_confirmation(self):
        def collect_issue(db, title, suffix, published='2026-11-29 13:55:00'):
            self.assertTrue(collect(db, lambda _: feed(title, published).replace(b'/example', suffix)))

        with TemporaryDirectory() as directory:
            path = Path(directory) / 'test.db'
            with closing(sqlite3.connect(path)) as legacy:
                legacy.execute('CREATE TABLE articles (url TEXT PRIMARY KEY, title TEXT NOT NULL, publisher TEXT NOT NULL, published TEXT NOT NULL)')
                legacy.execute('INSERT INTO articles VALUES (?, ?, ?, ?)', ('https://www.boannews.com/example', '이전 기사', '보안뉴스', ''))
                legacy.commit()
            with closing(connect(path)) as db, LocalServer((HOST, 0), Handler) as server:
                collect_issue(db, '이전 기사 수정', b'/example')
                self.assertIsNone(db.execute('SELECT first_collected FROM articles').fetchone()[0])
                collect_issue(db, '첫 방문 전 기사', b'/first')
                record_visit(db)
                self.assertIn('새 기사 0건', render(db, ''))
                collect_issue(db, '늦게 들어온 옛 기사', b'/late', '2000-01-01 12:04:05')
                first_collected = db.execute("SELECT first_collected FROM articles WHERE url LIKE '%/late'").fetchone()[0]
                collect_issue(db, '늦게 들어온 옛 기사 수정', b'/late', '2000-01-01 12:04:05')
                self.assertEqual(db.execute("SELECT first_collected FROM articles WHERE url LIKE '%/late'").fetchone()[0], first_collected)

                server.db_path = path
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                url = f'http://{HOST}:{server.server_port}/'
                try:
                    other_path = Path(directory) / 'other.db'
                    with patch('app.PORT', server.server_port), patch('app.APP_URL', url), \
                            patch('sys.argv', ['app.py', 'open', '--db', str(other_path)]), patch('app.webbrowser.open') as open_browser:
                        self.assertEqual(main(), 0)
                        open_browser.assert_called_once_with(url)
                    self.assertFalse(other_path.exists())
                    for query in ('', urlencode({'category': '사건·사고'}), 'new=1', ''):
                        with urlopen(url + '?' + query, timeout=3) as response:
                            html = response.read().decode()
                        self.assertIn('새 기사 1건', html)
                        self.assertIn('<article class="lead">', html)
                        self.assertEqual(html.count('늦게 들어온 옛 기사 수정'), 1)
                        self.assertIn('class="new-badge">새 기사</span> <a href="https://www.boannews.com/late"', html)
                        self.assertIn('2000-01-01 12:04', html)
                        if query == 'new=1':
                            self.assertNotIn('이전 기사 수정', html)
                    action = re.search(r'action="(/confirm\?[^\"]+)"', html).group(1)

                    collect_issue(db, '화면을 연 뒤 수집', b'/unseen')
                    request = Request(url.rstrip('/') + action, data=b'', headers={'Origin': url.rstrip('/')})
                    with urlopen(request, timeout=3) as response:
                        confirmed = response.read().decode()
                    self.assertIn('새 기사 1건', confirmed)
                    self.assertIn('class="new-badge">새 기사</span> <a href="https://www.boannews.com/unseen"', confirmed)
                    self.assertNotIn('class="new-badge">새 기사</span> <a href="https://www.boannews.com/late"', confirmed)
                    record_visit(db)
                    self.assertIn('새 기사 1건', render(db, ''))
                    record_visit(db)
                    self.assertIn('새 기사 0건', render(db, ''))
                finally:
                    server.shutdown()
                    thread.join()


class PresenceTest(unittest.TestCase):
    def test_session_lifetime_and_retry(self):
        import presence
        from io import BytesIO
        with closing(sqlite3.connect(':memory:')) as db:
            first = presence.session_key(db, 1)
            self.assertEqual(first, presence.session_key(db, 179))
            self.assertNotEqual(first, presence.session_key(db, 359))
            with patch('presence.next_attempt', 0), patch('presence.last_count', None):
                self.assertEqual(2, presence.heartbeat(db, lambda *a, **k: BytesIO(b'{"count":2}')))
                self.assertEqual(2, presence.heartbeat(db, lambda *a, **k: self.fail('duplicate pulse')))
                with patch('presence.next_attempt', 0):
                    self.assertIsNone(presence.heartbeat(db, lambda *a, **k: BytesIO(b'error')))


if __name__ == '__main__':
    unittest.main()
