"""배포: 테스트 → 버전 올림 → ZIP·latest.json 생성 → 커밋·태그·푸시 → GitHub Release 업로드."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
DEV_ONLY = {'.gitignore', 'AGENTS.md', 'release.py', '배포.cmd', 'test_app.py', 'test_release.py', 'get.ps1'}


def run(*args, capture=False):
    result = subprocess.run(args, cwd=ROOT, check=True, text=True, encoding='utf-8',
                            capture_output=capture)
    return result.stdout.strip() if capture else None


def bump(version, kind):
    major, minor, patch = map(int, version.split('.'))
    return f'{major}.{minor + 1}.0' if kind == 'feature' else f'{major}.{minor}.{patch + 1}'


def sources(root=ROOT):
    names = run('git', '-c', 'core.quotepath=false', 'ls-files', capture=True).splitlines()
    files = [root / name for name in names if name not in DEV_ONLY and not name.startswith('backend/')]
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
    # Per-file hashes let installers re-read what they wrote: company DRM can alter or block single files.
    manifest = {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    with ZipFile(archive, 'w', ZIP_DEFLATED) as bundle:
        for path in files:
            bundle.write(path, f'{name}/{path.relative_to(root).as_posix()}')
        bundle.writestr(f'{name}/MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=0))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    import updater
    latest = dict(version=version, url=f'{updater.DOWNLOADS}v{version}/{archive.name}', sha256=digest)
    (dist / 'latest.json').write_text(json.dumps(latest, ensure_ascii=False), encoding='utf-8')
    return archive


# A batch/PowerShell hybrid: cmd copies the file to a .ps1, re-saves it as UTF-8 with BOM (PowerShell 5.1 reads a
# BOM-less file in the PC's ANSI code page, which may be 949 or 65001) and runs it with -File. PowerShell reads the
# cmd lines as a comment. No downloaded code is executed: antivirus blocks that as a fileless attack.
ONLINE_HEADER = r"""<# :
@echo off
set "SBPS=%TEMP%\security-briefing-install.ps1"
copy /y "%~f0" "%SBPS%" >nul
powershell.exe -NoProfile -Command "[IO.File]::WriteAllText($env:SBPS, [IO.File]::ReadAllText($env:SBPS, [Text.Encoding]::UTF8), (New-Object Text.UTF8Encoding $true))"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SBPS%"
del "%SBPS%" >nul 2>&1
pause
goto :eof
#>
"""


def online_installer(dist, root=ROOT):
    script = ONLINE_HEADER + (root / 'get.ps1').read_text(encoding='utf-8')
    lines = script.replace('\r\n', '\n').split('\n')
    path = dist / 'install-online.cmd'
    path.write_bytes('\r\n'.join(lines).encode('utf-8'))  # cmd needs CRLF; no BOM so cmd's first line stays clean
    return path


def release_notes(version):
    """Public release page text for auditors; the change note stays in the git commit."""
    return f"""ISMS 심사원을 위한 보안 뉴스 수집 앱입니다. 보안뉴스, 데일리시큐, 전자신문 보안 분야와 주요 언론의 보안 관련 기사를 30분마다 모아 한 화면에 보여 줍니다. 매주 월요일에는 AI가 지난 한 주의 주요 사건을 정리하고, 심사 현장에서 확인할 질문과 증적을 담은 브리핑을 만들어 줍니다.

## 회사 보안 프로그램 때문에 압축이 풀리지 않는 PC
아래 **Assets**에서 `install-online.cmd`를 받아 더블클릭합니다. 압축을 풀지 않고 프로그램을 직접 받아 설치하며, 설치한 파일을 하나씩 다시 읽어 원본과 같은지 확인합니다. 보안 프로그램이 바꾼 파일이 있으면 그 파일 이름을 알려 줍니다. "Windows의 PC 보호" 창이 뜨면 **추가 정보 → 실행**을 누릅니다.

## 내려받기
1. 이 페이지 아래쪽 **Assets**에서 `security-briefing-{version}.zip`을 클릭합니다.
2. 브라우저가 파일을 **다운로드** 폴더에 저장합니다. 브라우저가 "일반적으로 다운로드되지 않는 파일"이라고 경고하면 **유지**(또는 **저장**)를 누릅니다.

`Source code (zip)`, `Source code (tar.gz)`, `latest.json`은 받지 않아도 됩니다.

## 설치 (Windows)
1. 받은 ZIP 파일을 마우스 오른쪽 버튼으로 눌러 **압축 풀기**를 합니다.
2. 풀린 폴더의 `install.cmd`를 더블클릭합니다. "Windows의 PC 보호" 창이 뜨면 **추가 정보 → 실행**을 누릅니다.
3. 바탕화면의 **보안 브리핑** 바로가기로 엽니다. 압축을 푼 폴더와 ZIP은 지워도 됩니다.

새 버전은 자동으로 설치됩니다. 지울 때는 바탕화면의 **보안 브리핑 제거**를 실행합니다.
"""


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
    run('gh', 'release', 'create', f'v{version}', str(archive), str(ROOT / 'dist' / 'latest.json'), str(online_installer(ROOT / 'dist')),
        '--title', f'보안 이슈 수집기 v{version}', '--notes', release_notes(version))
    print(f'v{version} 배포를 마쳤습니다. 설치된 PC는 다음 예약 수집(30분 이내)에 업데이트합니다.')


if __name__ == '__main__':
    main()
