"""Self-update from GitHub Releases, checked after each scheduled collect."""
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from urllib.request import Request, urlopen
from zipfile import ZipFile

REPO = 'sunggongoffice-tech/security-briefing'
LATEST = f'https://github.com/{REPO}/releases/latest/download/latest.json'
DOWNLOADS = f'https://github.com/{REPO}/releases/download/'
HERE = Path(__file__).resolve().parent
VERSION = HERE.joinpath('VERSION').read_text(encoding='utf-8').strip()


def parse(version):
    return tuple(int(part) for part in version.split('.'))


def installed_root():
    """IssueCollector folder when running from an installed app-x.y.z folder; None in a dev checkout."""
    return HERE.parent if HERE.name.startswith('app-') and HERE.parent.name == 'IssueCollector' else None


def get(url, limit):
    with urlopen(Request(url, headers={'User-Agent': f'IssueCollector/{VERSION} updater'}), timeout=60) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError('업데이트 파일 크기 제한 초과')
    return body


def prepare(root, fetch=get):
    """Unpack a newer release into root/app-<version>; return that folder, or None when already current."""
    info = json.loads(fetch(LATEST, 64 * 1024))
    version, url = info['version'], info['url']
    if parse(version) <= parse(VERSION):
        return None
    if not url.startswith(DOWNLOADS):
        raise ValueError('업데이트 주소가 올바르지 않습니다.')
    target = root / f'app-{version}'
    if (target / 'VERSION').is_file():
        if not verify(target):
            return target  # unpacked earlier, but that install did not finish: run it again
        shutil.rmtree(target, ignore_errors=True)  # a broken earlier attempt: fetch it again
    data = fetch(url, 200 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != info['sha256'].lower():
        raise ValueError('내려받은 업데이트 파일의 해시가 맞지 않습니다.')
    stage = root / f'app-{version}.tmp'
    shutil.rmtree(stage, ignore_errors=True)
    with ZipFile(BytesIO(data)) as bundle:
        bundle.extractall(stage)
    folders = list(stage.iterdir())
    content = folders[0] if len(folders) == 1 and folders[0].is_dir() else stage
    if content.joinpath('VERSION').read_text(encoding='utf-8').strip() != version:
        shutil.rmtree(stage, ignore_errors=True)
        raise ValueError('업데이트 파일의 버전이 맞지 않습니다.')
    changed = verify(content)
    if changed:
        shutil.rmtree(stage, ignore_errors=True)
        raise ValueError('보안 프로그램이 업데이트 파일을 바꾸거나 막았습니다: ' + ', '.join(changed[:3]))
    content.rename(target)
    shutil.rmtree(stage, ignore_errors=True)
    return target


def verify(folder):
    """Re-read every unpacked file against MANIFEST.json; returns the paths that differ or are missing."""
    manifest = folder / 'MANIFEST.json'
    if not manifest.is_file():
        return []  # releases before v1.3.1 carry no manifest
    changed = []
    for name, digest in json.loads(manifest.read_text(encoding='utf-8')).items():
        try:
            if hashlib.sha256((folder / name).read_bytes()).hexdigest() != digest:
                changed.append(name)
        except OSError:
            changed.append(name)
    return changed


def launch(target):
    """Hand over to the new version's installer; it waits for this collect run to exit."""
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    args = [str(powershell), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File',
            str(target / 'install.ps1'), '-Update', '-WaitPid', str(os.getpid())]
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        # Outlive the scheduled task's job object, which ends when this run exits.
        subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, close_fds=True, cwd=target)
    except OSError:
        subprocess.Popen(args, creationflags=flags, close_fds=True, cwd=target)
