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


if __name__ == '__main__':
    unittest.main()
