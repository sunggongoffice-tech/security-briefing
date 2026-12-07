"""Install official Windows x64 CLI packages under the current user's app directory."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.request import urlopen
from zipfile import ZipFile

NODE = 'node-v24.22.3-win-x64'
DIGEST = 'e612af99f626ab415ea225af6bce5c971feb448cb5cae250bb1c3fa50c5f7d9f'
PACKAGES = {'codex': '@openai/codex@0.171.0', 'gemini': '@google/gemini-cli@0.71.1'}
lock = Lock()


def root():
    return Path(os.environ['LOCALAPPDATA']) / 'IssueCollector' / 'ai-tools'


def launcher(provider):
    return root() / provider / (provider + '.cmd')


def install(provider):
    package = PACKAGES[provider]
    with lock:
        if launcher(provider).is_file():
            return
        base = root()
        base.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=base) as scratch:
            stage = Path(scratch)
            runtime = base / NODE
            if not (runtime/'node.exe').is_file():
                archive = stage/'node.zip'
                with urlopen('https://nodejs.org/dist/v24.22.3/'+NODE+'.zip',timeout=60) as response, archive.open('wb') as dest:
                    shutil.copyfileobj(response,dest)
                with archive.open('rb') as source:
                    if hashlib.file_digest(source,'sha256').hexdigest() != DIGEST:
                        raise ValueError('다운로드한 설치 파일 확인에 실패했습니다. 다시 시도하세요.')
                with ZipFile(archive) as bundle:
                    bundle.extractall(stage)
                (stage/NODE).rename(runtime)
            dest = stage/'package'
            dest.mkdir()
            env = os.environ.copy()
            env['PATH'] = str(runtime)+os.pathsep+env.get('PATH','')
            flags = getattr(subprocess,'CREATE_NO_WINDOW',0)
            subprocess.run([runtime/'node.exe',runtime/'node_modules/npm/bin/npm-cli.js','install','--global',
                            '--prefix',dest,'--registry=https://registry.npmjs.org','--no-audit','--no-fund',package],
                           cwd=stage,env=env,capture_output=True,check=True,timeout=600,creationflags=flags)
            # The npm Windows shim prefers the adjacent node.exe, even on a PC without Node on PATH.
            shutil.copyfile(runtime/'node.exe',dest/'node.exe')
            subprocess.run([str(dest/(provider+'.cmd')),'--version'],cwd=stage,env=env,check=True,
                           capture_output=True,timeout=40,creationflags=flags)
            dest.rename(base/provider)
