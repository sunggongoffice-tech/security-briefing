import json
from html import escape
from pathlib import Path
from urllib.parse import urlencode, urlsplit

FORMAT = 'isms-audit-2'


def prompt(week, evidence):
    instructions = Path(__file__).with_name('브리핑 프롬프트.txt').read_text(encoding='utf-8-sig')
    return instructions + '\n주간 시작일 ' + week + '\nRSS 자료\n' + json.dumps(evidence,ensure_ascii=False)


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
            refs, records = issue.get('sources'), issue.get('evidence')
            if not isinstance(refs,list) or not refs or not all(type(i) is int and i in ids for i in refs):
                raise ValueError()
            if not isinstance(records,list) or not 2<=len(records)<=3 or not all(check_text(v) for v in records):
                raise ValueError()
        task = data.get('practice')
        if data['issues']:
            if not isinstance(task,dict) or type(task.get('issue')) is not int or not 1<=task['issue']<=len(data['issues']):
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
        parts.append(f'<section class="audit-issue"><div class="audit-index">{i:02d}<span>{escape(issue["area"])}</span></div><h3>{escape(issue["title"])}</h3><p class="audit-fact"><b>보도 요지</b> {escape(issue["fact"])}</p><blockquote><small>현장 인터뷰</small>{escape(issue["question"])}</blockquote><div class="audit-grid"><section><h4>요청할 증적</h4><ul>{items}</ul></section><section><h4>표본 대조</h4><p>{escape(issue["compare"])}</p></section></div><p class="audit-follow"><b>추가 확인</b> {escape(issue["follow"])}</p><footer>{" ".join(refs)}</footer></section>')
    task = data.get('practice')
    if task:
        chosen = data['issues'][task['issue']-1]
        parts.append(f'<section class="audit-practice"><div class="practice-label">현장 확인 예시</div><h3>{escape(task["title"])}</h3><p class="practice-context"><strong>현장 상황</strong> {escape(task["scenario"])}</p><ol>')
        for step in task['steps']:
            parts.append(f'<li><div><h4>{escape(step["tool"])}</h4><p class="practice-screen">열어볼 화면 · {escape(step["screen"])}</p><p>{escape(step["check"])}</p></div></li>')
        parts.append(f'</ol><section class="practice-verdict"><h4>판단 기준</h4><p>{escape(task["judgment"])}</p></section><footer>연결된 심사 쟁점 · {task["issue"]:02d} {escape(chosen["title"])}</footer></section>')
    return ''.join(parts)+'</article>'
