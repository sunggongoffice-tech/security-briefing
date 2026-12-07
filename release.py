"""배포: 테스트 → 버전 올림 → ZIP·latest.json 생성 → 커밋·태그·푸시 → GitHub Release 업로드."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
DEV_ONLY = {'.gitignore', 'AGENTS.md', 'release.py', '배포.cmd', 'test_app.py', 'test_release.py'}


def run(*args, capture=False):
    result = subprocess.run(args, cwd=ROOT, check=True, text=True, encoding='utf-8',
                            capture_output=capture)
    return result.stdout.strip() if capture else None


def bump(version, kind):
    major, minor, patch = map(int, version.split('.'))
    return f'{major}.{minor + 1}.0' if kind == 'feature' else f'{major}.{minor}.{patch + 1}'


def sources(root=ROOT):
    names = run('git', '-c', 'core.quotepath=false', 'ls-files', capture=True).splitlines()
    files = [root / name for name in names if name not in DEV_ONLY]
    runtime = root / 'python'
    if not (runtime / 'pythonw.exe').is_file():
        raise SystemExit('python 폴더(Windows x64 embeddable Python)가 없습니다.')
    # A runtime once shipped without _socket/_ssl; the bundled Python must import the whole app.
    subprocess.run([str(runtime / 'python.exe'), '-c', 'import socket, ssl, sqlite3, ctypes, app, updater'],
                   cwd=root, check=True)
    return files + sorted(path for path in runtime.rglob('*') if path.is_file() and '__pycache__' not in path.parts)


def build(version, files, dist, root=ROOT):
    dist.mkdir(exist_ok=True)
    name = f'security-briefing-{version}'
    archive = dist / f'{name}.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
        for path in files:
            bundle.write(path, f'{name}/{path.relative_to(root).as_posix()}')
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    import updater
    latest = dict(version=version, url=f'{updater.DOWNLOADS}v{version}/{archive.name}', sha256=digest)
    (dist / 'latest.json').write_text(json.dumps(latest, ensure_ascii=False), encoding='utf-8')
    return archive


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--kind', choices=('feature', 'fix'))
    parser.add_argument('--notes')
    parser.add_argument('--dry-run', action='store_true', help='ZIP만 만들고 커밋·업로드하지 않음')
    args = parser.parse_args()

    if run('git', 'status', '--porcelain', capture=True) and not args.dry_run:
        raise SystemExit('커밋하지 않은 변경이 있습니다. 먼저 커밋하세요.')
    run(sys.executable, '-m', 'unittest', '-q', 'test_app', 'test_release')

    version_file = ROOT / 'VERSION'
    version = version_file.read_text(encoding='utf-8').strip()
    if args.dry_run:
        print(f'[dry-run] {build(version, sources(), ROOT / "dist")} (버전 유지, 커밋·업로드 안 함)')
        return
    first = not run('git', 'tag', '-l', 'v*', capture=True)
    if not first:
        kind = args.kind or {'1': 'feature', '2': 'fix'}.get(input('1) 기능 추가  2) 버그 수정 : ').strip())
        if not kind:
            raise SystemExit('1 또는 2를 입력하세요.')
        version = bump(version, kind)
    notes = args.notes or input(f'v{version} 변경 내용 한 줄: ').strip() or f'v{version}'

    if not first:
        version_file.write_text(version + '\n', encoding='utf-8')
        run('git', 'commit', '-q', '-am', f'v{version}: {notes}')
    archive = build(version, sources(), ROOT / 'dist')
    run('git', 'tag', f'v{version}')
    run('git', 'push', '-q', 'origin', 'HEAD', f'v{version}')
    run('gh', 'release', 'create', f'v{version}', str(archive), str(ROOT / 'dist' / 'latest.json'),
        '--title', f'보안 브리핑 v{version}', '--notes', notes)
    print(f'v{version} 배포를 마쳤습니다. 설치된 PC는 다음 예약 수집(30분 이내)에 업데이트합니다.')


if __name__ == '__main__':
    main()
