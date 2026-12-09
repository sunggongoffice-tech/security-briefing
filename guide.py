"""In-app help page (/help). Text only, so it never shows an outdated screenshot."""
from html import escape

SECTIONS = [
    ('start', '이 앱이 하는 일', '''
<p>보안 뉴스를 30분마다 자동으로 모아 한 화면에 보여 줍니다. 매주 월요일에는 지난 한 주의 주요 사건을 정리한 <b>주간 브리핑</b>과,
그 사건을 ISMS 심사 현장에서 확인할 질문으로 바꾼 <b>심사 참고자료</b>를 볼 수 있습니다.</p>
<p>설치한 뒤에는 따로 할 일이 없습니다. 기사 수집과 업데이트는 PC가 켜져 있는 동안 자동으로 진행됩니다.</p>'''),
    ('articles', '기사 보기', '''
<ul>
<li><b>분야 탭</b>: 사건·사고, 공공·정책(보안뉴스), 보안 전문 보도(데일리시큐·전자신문 보안), 주요 언론(연합뉴스·한국경제·SBS 중 제목에 보안 단어가 있는 기사)으로 나눠 봅니다.</li>
<li><b>지난번 이후 새 기사</b>: 바탕화면 바로가기로 마지막으로 연 뒤 들어온 기사입니다. <b>새 기사만 보기</b>로 추리고, 다 읽었으면 <b>여기까지 확인</b>을 누릅니다.</li>
<li><b>수집 상태</b>: 출처별 최근 수집 시각과 오류, 프로그램 버전을 보여 줍니다.</li>
<li><b>신문 / SF</b>: 화면 테마입니다. 내용은 같습니다. SF 테마의 관측창을 클릭하면 UFO가 나타납니다.</li>
<li><b>사용 안내</b>: 첫 화면의 버튼과 영역을 하나씩 짚어 줍니다.</li>
</ul>'''),
    ('weekly', '주간 브리핑 읽기', '''
<p>첫 화면의 <b>요약 서고</b>로 들어갑니다. 왼쪽 <b>주차별 기록</b>에서 주를 고르고, 위쪽에서 <b>기사 요약</b>과 <b>심사 참고자료</b>를 바꿔 봅니다.</p>
<ul>
<li><b>기사 요약</b>: 한 주의 흐름과 주요 사건별 요약입니다. 출처 번호를 누르면 근거 기사와 발췌가 열립니다.</li>
<li><b>심사 참고자료</b>: 쟁점마다 보도 요지, 현장 인터뷰 질문, 요청할 증적, 표본 대조 방법, 추가 확인 사항이 있습니다. 문서 끝에는 직접 따라 해 보는 실습이 한 건 붙습니다.</li>
<li>브리핑 이름 앞의 <b>공용</b>은 다른 분이 만들어 나눠 준 브리핑이고, <b>ChatGPT</b>·<b>Gemini</b>는 이 PC에서 직접 만든 브리핑입니다.</li>
</ul>
<p class="caution">AI 브리핑은 공개 기사를 바탕으로 한 참고자료입니다. 판단 근거로 쓰기 전에 원문 기사를 확인하세요.</p>'''),
    ('settings', '브리핑 받는 방법 고르기', '''
<p>요약 서고의 <b>설정</b>에서 고릅니다. 처음에는 <b>공용 브리핑 받기</b>로 되어 있습니다.</p>
<dl>
<dt>공용 브리핑 받기</dt><dd>AI 계정 없이, 배포하는 PC가 만든 브리핑을 30분마다 자동으로 받습니다. 받은 주차가 설정 화면에 표시됩니다. 바로 확인하려면 <b>지금 받기</b>를 누릅니다.</dd>
<dt>내 AI로 직접 만들기</dt><dd>ChatGPT나 Gemini 계정으로 이 PC에서 브리핑을 만듭니다. 공용 브리핑도 계속 받습니다.</dd>
<dt>만들어서 모두에게 배포</dt><dd>이 PC가 만든 브리핑을 다른 분들이 받아 가게 합니다. GitHub CLI가 설치된 PC에만 보입니다.</dd>
</dl>'''),
    ('ai', 'AI로 직접 만들기', '''
<ol>
<li><b>설정 → 내 AI로 직접 만들기</b>를 고릅니다.</li>
<li><b>계정 연결</b>에서 사용할 AI의 <b>설치</b>, 그다음 <b>로그인</b>을 누릅니다. ChatGPT는 무료 계정도 되고, API 키는 필요 없습니다.</li>
<li>요약 서고에서 AI를 고르고 <b>브리핑 생성</b>을 누릅니다. 1~3분 걸립니다.</li>
<li>이미 만든 주차를 새로 만들려면 <b>다시 만들기 → 기존 문서 바꾸기</b>를 누릅니다. 새 문서가 완성될 때만 바뀌고, 실패하면 기존 문서가 남습니다.</li>
<li>매주 자동으로 만들려면 설정의 <b>매주 자동 생성</b>에서 AI를 고르고 저장합니다. 월요일 첫 수집 때 만들어집니다.</li>
</ol>'''),
    ('manage', '업데이트 · 끄기 · 제거', '''
<ul>
<li><b>업데이트</b>: 새 버전이 나오면 30분 안에 자동으로 설치됩니다. 현재 버전은 첫 화면의 <b>수집 상태</b>에서 볼 수 있습니다.</li>
<li><b>서버 끄기</b>: 바탕화면의 <b>보안 브리핑 서버 끄기</b>를 실행합니다. 다시 열려면 <b>보안 브리핑</b> 바로가기를 엽니다. 기사 수집은 서버를 꺼도 계속됩니다.</li>
<li><b>제거</b>: 바탕화면의 <b>보안 브리핑 제거</b>를 실행합니다. 재부팅은 필요 없고, 마지막에 기사와 브리핑 기록을 지울지 묻습니다.</li>
</ul>'''),
    ('trouble', '문제가 생겼을 때', '''
<dl>
<dt>브라우저에서 화면이 열리지 않습니다</dt><dd>서버가 꺼진 상태입니다. 바탕화면의 <b>보안 브리핑</b> 바로가기를 다시 엽니다.</dd>
<dt>"8765 포트가 사용 중입니다"라고 나옵니다</dt><dd>다른 프로그램이 같은 자리를 쓰고 있습니다. 그 프로그램을 닫거나 PC를 다시 시작한 뒤 바로가기를 엽니다.</dd>
<dt>새 기사가 들어오지 않습니다</dt><dd>첫 화면의 <b>수집 상태</b>를 펼쳐 출처별 오류를 확인합니다. 인터넷 연결이 끊겼거나 언론사 RSS가 잠시 응답하지 않을 때 생기며, 다음 수집 때 다시 시도합니다.</dd>
<dt>공용 브리핑이 보이지 않습니다</dt><dd>설정에서 <b>지금 받기</b>를 누릅니다. 월요일 오전에는 배포하는 PC가 새 브리핑을 올리기 전일 수 있습니다.</dd>
<dt>수집 상태에 "업데이트 실패"가 보입니다</dt><dd>기존 버전은 그대로 동작합니다. 다음 수집 때 다시 시도합니다. 회사 보안 프로그램이 파일을 막았다는 안내가 계속되면 보안 담당자에게 문의하세요.</dd>
<dt>바탕화면에 아이콘이 보이지 않습니다</dt><dd>바탕화면 빈 곳을 클릭하고 <b>F5</b>를 누릅니다.</dd>
<dt>설치할 때 "Windows의 PC 보호" 창이 뜹니다</dt><dd>서명되지 않은 프로그램에 뜨는 안내입니다. <b>추가 정보 → 실행</b>을 누릅니다.</dd>
<dt>ZIP 압축이 풀리지 않습니다</dt><dd>회사 보안 프로그램이 압축 해제를 막는 경우입니다. 릴리스 페이지에서 <b>install-online.cmd</b>만 받아 실행하면 압축을 풀지 않고 설치합니다.</dd>
</dl>'''),
    ('data', '데이터와 보안', '''
<ul>
<li>기사와 브리핑은 이 PC의 <code>%LOCALAPPDATA%\\IssueCollector\\issues.db</code>에만 저장됩니다. 별도 서버는 없습니다.</li>
<li>화면은 이 PC 안(127.0.0.1)에서만 열립니다. 다른 PC에서 접속할 수 없습니다.</li>
<li>AI로 브리핑을 만들 때는 공개 기사의 제목·언론사·발행일·RSS 발췌만 보냅니다. AI가 파일을 읽거나 명령을 실행하는 기능은 막혀 있습니다.</li>
<li>업데이트 파일은 정해진 GitHub 저장소에서만 받고, 파일 해시가 맞을 때만 설치합니다.</li>
</ul>'''),
]


def page(version):
    toc = ''.join(f'<a href="#{key}">{title}</a>' for key, title, _ in SECTIONS)
    body = ''.join(f'<section id="{key}" class="help-section"><h2>{title}</h2>{html}</section>' for key, title, html in SECTIONS)
    return f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>도움말 · 보안 브리핑</title><link rel="stylesheet" href="/static/skins.css"><link rel="stylesheet" href="/static/archive.css">
<script src="/static/skins.js"></script>
<main class="archive help"><a href="/">← 기사 목록</a>
<div class="skin-switch" hidden><button data-skin-option="briefing">신문</button><button data-skin-option="sf">SF</button></div>
<h1>도움말</h1><nav class="help-toc" aria-label="도움말 목차">{toc}</nav>
<article class="folio">{body}<p class="help-version">보안 이슈 수집기 v{escape(version)}</p></article></main></html>'''
