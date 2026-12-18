from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app import UPDATE_STATUS, check_update, connect, render
import release
import updater


class UpdateTest(unittest.TestCase):
    def make_release(self, base, version):
        tree = base / 'src'
        (tree / 'python').mkdir(parents=True)
        (tree / 'python' / 'pythonw.exe').write_bytes(b'stub')
        (tree / 'VERSION').write_text(version + '\n', encoding='utf-8')
        (tree / '브리핑 프롬프트.txt').write_text('규칙', encoding='utf-8')
        files = [tree / 'VERSION', tree / '브리핑 프롬프트.txt', tree / 'python' / 'pythonw.exe']
        archive = release.build(version, files, base / 'dist', root=tree)
        latest = (base / 'dist' / 'latest.json').read_bytes()
        return archive.read_bytes(), latest

    def test_newer_release_is_verified_and_unpacked_beside_current(self):
        newer = release.bump(updater.VERSION, 'fix')
        self.assertEqual(release.bump('1.2.3', 'feature'), '1.3.0')
        with TemporaryDirectory() as directory:
            base = Path(directory)
            data, latest = self.make_release(base, newer)
            info = json.loads(latest)
            self.assertTrue(info['url'].startswith(updater.DOWNLOADS + f'v{newer}/'))
            fetch = lambda url, limit: latest if url == updater.LATEST else data
            root = base / 'IssueCollector'
            root.mkdir()
            target = updater.prepare(root, fetch)
            self.assertEqual(target, root / f'app-{newer}')
            self.assertEqual((target / '브리핑 프롬프트.txt').read_text(encoding='utf-8'), '규칙')
            self.assertEqual([p.name for p in root.iterdir()], [f'app-{newer}'])  # no staging leftovers
            self.assertEqual(updater.verify(target), [])
            (target / '브리핑 프롬프트.txt').write_text('보안 프로그램이 바꿈', encoding='utf-8')
            self.assertEqual(updater.verify(target), ['브리핑 프롬프트.txt'])
            (target / 'python' / 'pythonw.exe').unlink()
            self.assertIn('python/pythonw.exe', updater.verify(target))
            (target / '브리핑 프롬프트.txt').write_text('규칙', encoding='utf-8')

            tampered = lambda url, limit: latest if url == updater.LATEST else data + b'x'
            (target / 'VERSION').unlink()
            with self.assertRaises(ValueError):
                updater.prepare(root, tampered)

            current = json.dumps(dict(info, version=updater.VERSION)).encode()
            self.assertIsNone(updater.prepare(root, lambda url, limit: current))
            foreign = json.dumps(dict(info, url='https://example.com/x.zip')).encode()
            with self.assertRaises(ValueError):
                updater.prepare(root, lambda url, limit: foreign)

    def test_update_failure_shows_in_status_and_success_clears_it(self):
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'test.db')) as db:
            def offline(root):
                raise OSError('네트워크 없음')
            launched = []
            check_update(db, Path(directory), prepare=offline)
            self.assertIn('업데이트 실패 · 네트워크 없음', render(db, ''))
            check_update(db, Path(directory), prepare=lambda root: root, launch=launched.append)
            self.assertEqual(launched, [Path(directory)])
            self.assertNotIn('업데이트 실패', render(db, ''))
            self.assertIn(f'v{updater.VERSION}', render(db, ''))
            self.assertIsNotNone(db.execute('SELECT last_success FROM feed_status WHERE category=?', (UPDATE_STATUS,)).fetchone()[0])
            check_update(db)  # dev checkout: no installed root, so nothing happens



class WeeklyTest(unittest.TestCase):
    def test_gemini_policy_denies_all_tools_and_settings_list_new_models(self):
        from unittest.mock import patch
        import subprocess
        import weekly
        seen = {}

        def fake_run(args, **kwargs):
            seen['args'] = args
            seen['policy'] = Path(args[args.index('--policy') + 1]).read_text(encoding='utf-8')
            return subprocess.CompletedProcess(args, 0, b'{"response": "OK"}', b'')

        with patch.object(weekly, 'cli', return_value='gemini'), patch.object(weekly.subprocess, 'run', fake_run):
            self.assertEqual(weekly.invoke('gemini', 'p', 'gemini-3.8-flash'), 'OK')
        self.assertIn('toolName = "*"', seen['policy'])
        self.assertIn('decision = "deny"', seen['policy'])
        self.assertEqual(seen['args'][1:3], ['--model', 'gemini-3.8-flash'])
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'test.db')) as db:
            html = weekly.settings(db)
        self.assertIn('Gemini 3.1-pro-preview', html)
        self.assertIn('value="gemini-2.5-flash"', html)


class RegenerateTest(unittest.TestCase):
    def test_replace_overwrites_only_after_a_valid_new_report(self):
        from datetime import datetime, timedelta
        from unittest.mock import patch
        import weekly
        start = datetime(2026, 11, 16, tzinfo=weekly.KST)
        def reply(lead):
            return json.dumps({'focus': '제목', 'lead': lead, 'issues': [], 'practice': None,
                               'news': {'lead': lead, 'trends': [], 'policy': [], 'watch': [], 'items': [{'title': '사건', 'body': '요약', 'sources': [1]}]}}, ensure_ascii=False)
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'test.db')) as db:
            with db:
                db.execute("INSERT INTO articles VALUES ('https://example.com/a','기사','보안뉴스','2026-11-17T01:00:00+00:00',NULL)")
                db.execute("INSERT INTO excerpts VALUES ('https://example.com/a','발췌')")
            body = lambda: json.loads(db.execute('SELECT body FROM weekly_reports').fetchone()[0])['news']['lead']
            with patch.object(weekly, 'invoke', return_value=reply('처음')):
                self.assertTrue(weekly.generate(db, 'codex', start, start + timedelta(days=7)))
            with patch.object(weekly, 'invoke', return_value=reply('두번째')):
                self.assertFalse(weekly.generate(db, 'codex', start, start + timedelta(days=7)))
                self.assertEqual(body(), '처음')
                self.assertIn('다시 만들기', weekly.archive(db, '2026-11-16'))
                self.assertTrue(weekly.generate(db, 'codex', start, start + timedelta(days=7), replace=True))
                self.assertEqual(body(), '두번째')
            with patch.object(weekly, 'invoke', return_value='깨진 응답'):
                with self.assertRaises(ValueError):
                    weekly.generate(db, 'codex', start, start + timedelta(days=7), replace=True)
            self.assertEqual(body(), '두번째')
            self.assertEqual(db.execute('SELECT count(*) FROM weekly_jobs').fetchone()[0], 0)


class SharedBriefingTest(unittest.TestCase):
    def report(self, lead, url='https://example.com/a'):
        body = json.dumps({'format': 'isms-audit-2', 'focus': 'f', 'lead': lead, 'issues': [], 'practice': None,
                           'news': {'lead': lead, 'items': [{'title': 't', 'body': 'b', 'sources': [1]}],
                                    'references': [{'id': 1, 'title': '기사', 'publisher': 'p', 'url': url}]}}, ensure_ascii=False)
        return body, json.dumps([{'id': 1, 'title': '기사', 'publisher': 'p', 'url': url}], ensure_ascii=False)

    def test_publisher_uploads_changes_once_and_receivers_show_them(self):
        import subprocess
        from unittest.mock import patch
        import audit_report, shared, weekly
        fmt = audit_report.FORMAT
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'pub.db')) as pub,                 closing(connect(Path(directory) / 'sub.db')) as sub:
            body, sources = self.report('공유할 흐름')
            body = body.replace('isms-audit-2', fmt)
            with pub:
                pub.execute('INSERT INTO weekly_reports VALUES (?,?,?,?)', ('2026-11-30', 'codex', body, sources))
            calls = []
            def run(args, **kwargs):
                calls.append(args[1:3])
                ok = args[2] == 'create' or len(calls) > 2
                return subprocess.CompletedProcess(args, 0 if ok else 1, b'', b'')
            self.assertFalse(shared.publish(pub, run))  # off by default
            shared.set_publish(pub, True)
            with patch.object(shared, 'gh', return_value='gh'):
                self.assertTrue(shared.publish(pub, run))   # upload fails, release gets created
                self.assertEqual(calls, [['release', 'upload'], ['release', 'create']])
                self.assertFalse(shared.publish(pub, run))  # unchanged: nothing uploaded
            payload = shared.export(pub)
            self.assertEqual(shared.receive(pub, lambda url, limit: payload), 0)  # publisher never imports its own
            self.assertEqual(shared.receive(sub, lambda url, limit: payload), 1)
            self.assertEqual(shared.receive(sub, lambda url, limit: payload), 0)
            html = weekly.panel(sub, *[__import__('datetime').datetime(2026, 11, 30, tzinfo=weekly.KST) + __import__('datetime').timedelta(days=d) for d in (0, 7)])
            self.assertIn('공용 주간 브리핑', html)
            self.assertIn('공유할 흐름', html)
            bad_body, bad_sources = self.report('나쁜 링크', 'javascript:alert(1)')
            bad = json.dumps({'format': 1, 'weeks': {'2026-11-23': {'provider': 'codex', 'body': bad_body.replace('isms-audit-2', fmt), 'sources': json.loads(bad_sources)}}}).encode()
            self.assertEqual(shared.receive(sub, lambda url, limit: bad), 0)
            from urllib.error import HTTPError
            def missing(url, limit):
                raise HTTPError(url, 404, 'Not Found', None, None)
            shared.receive(sub, missing)
            self.assertIsNone(sub.execute('SELECT last_error FROM feed_status WHERE category=?', (shared.STATUS,)).fetchone()[0])


class BriefingModeTest(unittest.TestCase):
    def test_modes_drive_the_settings_screen(self):
        from unittest.mock import patch
        import shared, weekly
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'm.db')) as db:
            self.assertEqual(shared.mode(db), 'receive')  # fresh PC: just receive
            with patch.object(shared, 'gh', return_value=None):
                html = weekly.settings(db, '공용 브리핑 0주치를 받아 두었습니다.')
                self.assertIn('class="notice"', html)
                self.assertIn('aria-pressed="true"><strong>공용 브리핑 받기', html)
                self.assertIn('아직 받은 공용 브리핑이 없습니다', html)
                self.assertIn('<details class="ai-settings">', html)
                self.assertNotIn('value="publish"', html)  # no GitHub CLI: no publish card
                with self.assertRaises(ValueError):
                    shared.set_mode(db, 'publish')
            shared.set_mode(db, 'ai')
            with patch.object(shared, 'gh', return_value=None):
                html = weekly.settings(db)
            self.assertNotIn('<details class="ai-settings">', html)
            with patch.object(shared, 'gh', return_value='gh'):
                shared.set_mode(db, 'publish')
                self.assertTrue(shared.state(db)['publish'])
                self.assertIn('배포할 브리핑이 아직 없습니다', weekly.settings(db))
            shared.set_mode(db, 'receive')
            self.assertFalse(shared.state(db)['publish'])
            self.assertEqual(weekly.week_chips(['2026-11-30']), '<li>11/30 주</li>')
            self.assertEqual(weekly.kst_label('2026-12-07T06:46:33+00:00'), '12/7 15:46')


class HelpPageTest(unittest.TestCase):
    def test_help_page_is_served_and_linked(self):
        from threading import Thread
        from urllib.request import urlopen
        from app import HOST, Handler, LocalServer, render
        import weekly
        with TemporaryDirectory() as directory, LocalServer((HOST, 0), Handler) as server:
            server.db_path = Path(directory) / 'h.db'
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urlopen(f'http://{HOST}:{server.server_port}/help', timeout=5) as response:
                    html = response.read().decode()
                for heading in ('기사 보기', '브리핑 받는 방법 고르기', '문제가 생겼을 때', f'v{updater.VERSION}'):
                    self.assertIn(heading, html)
            finally:
                server.shutdown()
                thread.join()
            with closing(connect(server.db_path)) as db:
                self.assertIn('href="/help"', render(db, ''))
                self.assertIn('/help#weekly', weekly.archive(db))


class ArticleListTest(unittest.TestCase):
    def test_recent_week_by_day_and_past_weeks(self):
        from app import render
        with TemporaryDirectory() as directory, closing(connect(Path(directory) / 'l.db')) as db:
            rows = [('https://e.com/new', '최근 기사', '2026-12-08T01:00:00+00:00'),
                    ('https://e.com/same', '같은 날 기사', '2026-12-08T03:00:00+00:00'),
                    ('https://e.com/edge', '일주일 끝 기사', '2026-12-02T01:00:00+00:00'),
                    ('https://e.com/old', '지난주 기사', '2026-11-25T01:00:00+00:00')]
            with db:
                for url, title, published in rows:
                    db.execute('INSERT INTO articles VALUES (?,?,?,?,?)', (url, title, '보안뉴스', published, '2000-01-01T00:00:00+00:00'))
                    db.execute("INSERT INTO categories VALUES (?, '사건·사고')", (url,))
                db.execute("INSERT INTO visit_state VALUES (1, '2026-12-31T00:00:00+00:00', '2026-12-31T00:00:00+00:00')")
            html = render(db, '')
            self.assertIn('12월 8일 (화)<span>2건</span>', html)
            self.assertIn('일주일 끝 기사', html)          # 12/2 is within the 7 days up to 12/8
            self.assertNotIn('지난주 기사', html)
            self.assertIn('href="/?category=&amp;week=2026-11-23">11/23 주 <span>1건</span>', html)
            past = render(db, '', week='2026-11-23')
            self.assertIn('지난주 기사', past)
            self.assertNotIn('https://e.com/new', past.split('class="older-weeks"')[0])
            self.assertIn('← 최근 기사', past)


class EditorialTest(unittest.TestCase):
    def test_select_evidence_and_updates(self):
        from selection import select
        rows = [dict(title=title, body=body, published=str(i), url=str(i))
                for i, (title, body) in enumerate([
                    ('해킹으로 개인정보 유출', ''), ('제품 출시 행사', '출시'),
                    ('조사 결과 과징금', '조사'), ('조사 결과 과징금', '조사'),
                    ('전체 시설 재가동', '복구 완료')])]
        self.assertEqual([r['url'] for r in select(rows, 2)], ['3', '4'])

    def test_trend_needs_two_sources_and_old_editions_still_render(self):
        import audit_report
        item = dict(title='이슈', body='보도', sources=[1])
        news = dict(lead='요약', items=[item], policy=[], watch=[], trends=[item])
        with self.assertRaises(ValueError):
            audit_report.validate_news(news, {1})
        legacy = dict(focus='이전 문서', lead='요지', issues=[], practice=None)
        self.assertIn('이전 문서', audit_report.render(legacy, [], '', ''))


if __name__ == '__main__':
    unittest.main()
