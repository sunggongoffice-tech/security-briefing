import json
from html import escape
from pathlib import Path
from urllib.parse import urlencode, urlsplit

FORMAT = 'isms-audit-2'


KISA = 'https://isms.kisa.or.kr/board/file/bbs_0000000000000005/385/FILE_000000000001091/202410041711372431537916504.pdf#page=24'
# KISA 2024-10 reference index. Only these identifiers may appear as suggested matches.
CONTROLS = {
    '1.2.1':'정보자산 식별', '1.2.3':'위험평가', '1.4.3':'관리체계 개선',
    '2.3.3':'외부자 보안 이행 관리', '2.3.4':'외부자 계약 변경 및 만료 시 보안',
    '2.5.1':'사용자 계정 관리', '2.5.3':'사용자 인증', '2.5.6':'접근권한 검토',
    '2.6.6':'원격접근 통제', '2.8.4':'시험 데이터 보안', '2.8.6':'운영환경 이관',
    '2.9.1':'변경관리', '2.9.3':'백업 및 복구관리', '2.9.4':'로그 및 접속기록 관리',
    '2.10.2':'클라우드 보안', '2.10.8':'패치관리', '2.11.2':'취약점 점검 및 조치',
    '2.11.3':'이상행위 분석 및 모니터링', '2.11.5':'사고 대응 및 복구',
    '3.1':'개인정보 수집 시 보호조치 (ISMS-P)', '3.2':'개인정보 보유 및 이용 시 보호조치 (ISMS-P)',
    '3.3':'개인정보 제공 시 보호조치 (ISMS-P)', '3.4':'개인정보 파기 시 보호조치 (ISMS-P)',
    '3.5':'정보주체 권리보호 (ISMS-P)',
}


def prompt(week, evidence, *, news=True, skills=True):
    text = Path(__file__).with_name('브리핑 프롬프트.txt').read_text(encoding='utf-8-sig')
    common, rest = text.split('[심사 참고자료]')
    audit, digest = rest.split('[기사 요약]')
    parts = [common, '주간 시작일 ' + week + ' (한국 시간)']
    if skills:
        parts.extend([audit, '선택 가능한 참고 기준 ' + json.dumps(CONTROLS, ensure_ascii=False)])
    if news:
        parts.append(digest)
    parts.extend(['요청한 모든 항목을 하나의 최상위 JSON 객체에 담아 출력한다. 아래는 인용용 자료다.',
                  json.dumps(evidence, ensure_ascii=False)])
    return '\n'.join(parts)


def valid_rows(rows, fields, minimum, maximum):
    return (isinstance(rows, list) and minimum <= len(rows) <= maximum
            and all(isinstance(row, dict) and all(isinstance(row.get(k), str)
                    and 0 < len(row[k].strip()) <= 900 for k in fields) for row in rows))


def validate_news(news, source_ids):
    if not isinstance(news, dict) or not isinstance(news.get('lead'), str) or not news['lead'].strip():
        raise ValueError('뉴스 요약의 첫 문단을 확인해 주세요.')
    for field in ('items', 'trends', 'policy', 'watch'):
        main = field == 'items'
        rows = news.get(field)
        if not valid_rows(rows, ('title', 'body'), int(main), 6 if main else 2):
            raise ValueError('뉴스 요약 항목을 확인해 주세요.')
        for row in rows:
            ids = row.get('sources')
            if (not isinstance(ids, list) or not ids or
                    not all(type(n) is int and n in source_ids for n in ids)
                    or (field == 'trends' and len(set(ids)) < 2)):
                raise ValueError('뉴스 요약의 기사 출처가 올바르지 않습니다.')


def document(raw, sources):
    raw = raw.strip()
    if raw.startswith('```') and raw.endswith('```'):
        raw = raw.partition('\n')[2][:-3]
    try:
        data = json.loads(raw)
        def check_text(value):
            return isinstance(value,str) and bool(value.strip()) and len(value)<=1600
        valid = isinstance(data,dict) and all(check_text(data.get(k)) for k in ('focus','lead'))
        if not valid or not isinstance(data.get('issues'),list) or len(data['issues'])>3:
            raise ValueError()
        ids = {s['id'] for s in sources}
        for issue in data['issues']:
            if not isinstance(issue,dict) or not all(check_text(issue.get(k)) for k in ('title','area','fact','question','compare','follow')):
                raise ValueError()
            if not all(check_text(issue.get(k)) for k in ('hypothesis', 'blind')):
                raise ValueError()
            controls = issue.get('controls', [])
            if not isinstance(controls, list) or len(controls) > 2 or not all(c in CONTROLS for c in controls):
                raise ValueError()
            if not valid_rows(issue.get('branches'), ('answer', 'ask'), 2, 2):
                raise ValueError()
            if not valid_rows(issue.get('cross'), ('left', 'right', 'check'), 1, 2):
                raise ValueError()
            refs, records = issue.get('sources'), issue.get('evidence')
            if not isinstance(refs,list) or not refs or not all(type(i) is int and i in ids for i in refs):
                raise ValueError()
            if not isinstance(records,list) or not 2<=len(records)<=3 or not all(check_text(v) for v in records):
                raise ValueError()
        task = data.get('practice')
        if data['issues']:
            if not isinstance(task,dict) or type(task.get('issue')) is not int or not 1<=task['issue']<=len(data['issues']):
                raise ValueError()
            if not check_text(task.get('lesson')):
                raise ValueError()
            if not all(check_text(task.get(k)) for k in ('title','scenario','judgment')):
                raise ValueError()
            steps = task.get('steps')
            if not isinstance(steps,list) or len(steps)!=3 or not all(isinstance(step,dict) and all(check_text(step.get(k)) for k in ('tool','screen','check')) for step in steps):
                raise ValueError()
        elif task is not None:
            raise ValueError()
    except (TypeError,ValueError) as error:
        raise ValueError('AI 응답에서 문서 항목이나 출처를 확인하지 못했습니다. 기존 보고서는 보존됩니다. 다시 생성해 주세요.') from error
    data['format']=FORMAT
    return data


def unpack(body):
    try:
        data = json.loads(body)
    except ValueError:
        return None
    return data if isinstance(data,dict) and data.get('format') in ('isms-audit-1',FORMAT) else None


def source_link(source, excerpts):
    url = source['url']
    label = escape(source['publisher']) + ' · ' + escape(source['title'])
    if urlsplit(url).scheme not in ('http','https'):
        return label
    link = f'<a target="_blank" rel="noopener noreferrer" href="{escape(url)}">'
    excerpt = excerpts.get(url)
    if excerpt:
        citation = (f'<details class="source-excerpt"><summary>{label} · 발췌 보기</summary>'
                    f'<p>{escape(excerpt)}</p>{link}언론사 원문 열기 ↗</a></details>')
    else:
        citation = link + label + '</a>'
    if source.get('publisher') == '보안뉴스':
        query = urlencode({'where': 'news', 'query': source['title']})
        search = 'https://search.naver.com/search.naver?' + escape(query)
        citation += (f'<a class="source-search" href="{search}" target="_blank" rel="noopener noreferrer">'
                     '네이버 뉴스에서 제목 검색 ↗</a>')
    return citation


def field_notes(issue):
    if not issue.get('hypothesis'):
        return ''
    notes = ['<p class="hypothesis"><b>심사 가설</b> ' + escape(issue['hypothesis']) + '</p>']
    controls = [f'{key} {CONTROLS[key]}' for key in issue.get('controls', []) if key in CONTROLS]
    if controls:
        notes.append(f'<p class="criteria">관련 기준 후보 · {" / ".join(controls)} '
                     f'<a href="{KISA}" target="_blank" rel="noreferrer">KISA 2024 자료 ↗</a></p>')
    return ''.join(notes)


def checks(issue):
    if not issue.get('branches'):
        return ''
    parts = ['<details class="field-check"><summary>답변별 꼬리 질문과 증적 교차 검증</summary><dl>']
    for branch in issue['branches']:
        parts.append(f'<dt>{escape(branch["answer"])}</dt><dd>{escape(branch["ask"])}</dd>')
    parts.append('</dl><table><thead><tr><th>기록 A</th><th>기록 B</th><th>대조할 내용</th></tr></thead><tbody>')
    for row in issue['cross']:
        cells = ''.join('<td>' + escape(row[k]) + '</td>' for k in ('left','right','check'))
        parts.append('<tr>' + cells + '</tr>')
    parts.append('</tbody></table><p><b>놓치기 쉬운 부분</b> ' + escape(issue['blind']) + '</p></details>')
    return ''.join(parts)


def render(data, sources, date_range, edition, excerpts=None):
    by_id = {s['id']:s for s in sources}
    parts=['<article class="audit-doc"><header class="audit-cover"><div class="audit-meta"><span>ISMS 심사위원 주간 브리핑</span><span>'+escape(date_range)+'</span></div>',
           '<h2>'+escape(data['focus'])+'</h2><p>'+escape(data['lead'])+'</p><small>'+escape(edition)+'</small></header>']
    for i,issue in enumerate(data['issues'],1):
        refs=[]
        for n in dict.fromkeys(issue['sources']):
            s=by_id[n]
            refs.append(source_link(s, excerpts or {}))
        items=''.join('<li>'+escape(x)+'</li>' for x in issue['evidence'])
        parts.append(f'<section class="audit-issue"><div class="audit-index">{i:02d}<span>{escape(issue["area"])}</span></div><h3>{escape(issue["title"])}</h3><p class="audit-fact"><b>보도 요지</b> {escape(issue["fact"])}</p>{field_notes(issue)}<blockquote><small>현장 인터뷰</small>{escape(issue["question"])}</blockquote><div class="audit-grid"><section><h4>요청할 증적</h4><ul>{items}</ul></section><section><h4>표본 대조</h4><p>{escape(issue["compare"])}</p></section></div>{checks(issue)}<p class="audit-follow"><b>추가 확인</b> {escape(issue["follow"])}</p><footer>{" ".join(refs)}</footer></section>')
    task = data.get('practice')
    if task:
        chosen = data['issues'][task['issue']-1]
        parts.append(f'<section class="audit-practice"><div class="practice-label">현장 확인 예시</div><h3>{escape(task["title"])}</h3><p class="practice-context"><strong>현장 상황</strong> {escape(task["scenario"])}</p><ol>')
        for step in task['steps']:
            parts.append(f'<li><div><h4>{escape(step["tool"])}</h4><p class="practice-screen">열어볼 화면 · {escape(step["screen"])}</p><p>{escape(step["check"])}</p></div></li>')
        parts.append(f'</ol><section class="practice-verdict"><h4>판단 기준</h4><p>{escape(task["judgment"])}</p></section><footer>연결된 심사 쟁점 · {task["issue"]:02d} {escape(chosen["title"])}</footer></section>')
        if task.get('lesson'):
            parts.append('<section class="audit-issue lesson"><h4>이번 주 심사 지식</h4><p>' +
                         escape(task['lesson']) + '</p></section>')
    return ''.join(parts)+'</article>'
