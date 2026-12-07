# 보안 브리핑(이슈 수집기) — 실행 지침

2026-12-07 · 개정 r1 · 모든 AI 작업자 공통.

## 무엇인가

ISMS 심사원(외부)용 Windows 데스크톱 앱. 보안 RSS를 30분마다 모아 `127.0.0.1:8765`에 보여 주고, Codex/Gemini CLI로 월요일 주간 브리핑을 만든다. 순수 Python 표준 라이브러리, 의존성 추가 금지.

## 기본 원칙

- 코딩 전에 가정을 드러내고, 헷갈리면 묻는다.
- 요청 범위만 최소로 고친다. 발견한 무관한 문제는 보고서 「남은 것」에 적는다.
- 확인 가능한 성공 기준(시험)을 먼저 정하고 통과할 때까지 반복한다.

## 구조

| 파일 | 역할 |
|---|---|
| `app.py` | 수집(`collect`), 서버(`open`/`serve`), 화면, 업데이트 상태 표시 |
| `weekly.py`, `audit_report.py`, `브리핑 프롬프트.txt` | AI 주간 브리핑 생성·검증·프롬프트 |
| `updater.py` | GitHub Releases `latest.json` 확인 → SHA-256 검증 → `app-<버전>` 폴더 준비 → `install.ps1 -Update` |
| `install.ps1` / `uninstall.ps1` / `stop-server.ps1` | 버전별 폴더 설치, 재부팅 없는 제거, 서버 종료 |
| `release.py` / `배포.cmd` | 배포(테스트→버전→ZIP→태그→Release) |

설치 위치는 `%LOCALAPPDATA%\IssueCollector\app-<버전>`, 데이터는 `issues.db`, AI CLI는 `ai-tools`.

## 지켜야 할 규칙 (시험으로 묶여 있음)

- 실행 중인 파일을 덮어쓰지 않는다. 새 버전은 항상 새 `app-<버전>` 폴더에 넣는다.
- 업데이트 ZIP은 `latest.json`의 SHA-256과 일치해야 하고, 주소는 이 저장소의 releases/download 아래여야 한다.
- 개발 폴더에서 `collect`를 돌려도 설치본을 건드리지 않는다(`updater.installed_root()`가 None).
- 서버·설치 스크립트가 띄우는 프로세스의 작업 폴더는 설치 폴더로 둔다. 압축 푼 폴더를 잠그면 안 된다.
- 브리핑 말투: 심사 메모 개조식, 질문 해요체, 사실·뉴스 기사체. 금지 표현 목록은 프롬프트에 있다. 프롬프트를 바꾸면 실제 생성 1회와 `natural-korean` lint로 확인한다.

## 완료

- `python -m unittest test_app test_release` 통과.
- 설치·업데이트·제거를 건드렸으면 실제 PC에서 설치 → 업데이트(가짜 상위 버전) → 제거를 한 번 돌린다.
- 배포·GitHub 업로드는 사용자 승인 뒤에만 한다.
- 보고: 달라진 결과 / 검증 범위 / 남은 것. 근거 수준 [확인]/[보고만]/[추정]/[확인 불가]를 붙인다.

## 실행 경계

- `python/` 런타임, `_old/`, `dist/`, `*.db`는 git에 넣지 않는다.
- 사용자 `issues.db`를 지우거나 덮어쓰지 않는다. 시험은 임시 DB로 한다.
