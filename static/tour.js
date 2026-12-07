const start = document.querySelector('#tour-start');
const tour = document.querySelector('#tour');
const ring = tour.querySelector('.tour-ring');
const card = tour.querySelector('.tour-card');
const previous = tour.querySelector('#tour-prev');
const next = tour.querySelector('#tour-next');

const tourStops = [
    ['[data-skin-option="briefing"]', '신문', '밝은 바탕에서 기사 제목을 읽습니다. 고른 화면은 다음 방문에도 유지됩니다.'],
    ['[data-skin-option="sf"]', 'SF', '어두운 관측실로 전환합니다. 오늘 발행된 기사에는 제목 아래로 레이저가 지나갑니다.'],
    ['.weekly-destinations a[href="/archive"]', '요약 서고', '한 주의 주요 뉴스를 읽으려면 이 카드를 여세요. 주차별 기록에서 원하는 주를 고르고, 요약 아래의 출처를 펼치면 기사 발췌와 원문 링크를 볼 수 있습니다.'],
    ['.weekly-destinations a[href="/skills"]', '심사 참고자료', 'ISMS 현장 인터뷰를 준비할 때 이 카드를 여세요. 주차를 고르면 그 주의 보안 이슈별로 담당자에게 물을 질문, 요청할 증적, 기록을 대조하는 방법을 확인할 수 있습니다.'],
    ['.scope .viewport', '항해 관측창', '우주 비행을 표현한 장면입니다. 아래에는 가장 최근 수집 시각과 저장된 기사 수가 표시됩니다.'],
    ['.masthead summary', '수집 상태', '펼치면 각 채널의 최근 성공 시각과 오류를 볼 수 있습니다.'],
    ['nav[aria-label="분야 필터"]', '분야 선택', '보안 전문 보도에서는 데일리시큐와 전자신문 보안 섹션의 기사를 봅니다. 주요 언론에서는 연합뉴스·한국경제·SBS의 보안 기사를 봅니다.'],
    ['#new-heading', '지난번 이후 새 기사', '지금 선택한 분야에서 지난 방문 이후 처음 수집한 기사 수입니다.'],
    ['.visit a', '새 기사 필터', '새 기사만 보기로 목록을 좁히거나 모든 기사 보기로 돌아갑니다.'],
    ['.visit button', '여기까지 확인', '현재 목록의 최신 수집 시점까지 확인한 것으로 표시합니다. 기사는 목록에 보관됩니다.'],
    ['.lead, .articles li', '기사 읽기', '왼쪽에는 분야와 제목, 오른쪽에는 언론사와 발행 시각이 있습니다. 제목을 누르면 원문이 새 탭에서 열립니다.'],
    ['.channel-list', '수집 채널', '출처별 수집 결과와 마지막 성공 시각을 확인합니다.'],
    ['.distribution', '언론사별 보관 기사', '지금까지 저장된 기사가 언론사마다 몇 건인지 보여줍니다.'],
];
let stops = [];
let index = 0;
let initialScroll = 0;

function positionTour() {
    if (!tour.open) return;
    const target = stops[index].element.getBoundingClientRect();
    const margin = 8;
    const width = tour.clientWidth;
    const height = tour.clientHeight;
    const left = Math.max(2, target.left - 4);
    const top = Math.max(2, target.top - 4);
    const bottom = Math.min(height - 2, target.bottom + 4);
    const right = Math.min(width - 2, target.right + 4);
    Object.assign(ring.style, {left: left+'px', top: top+'px',
        width: Math.max(0,right-left)+'px', height: Math.max(0,bottom-top)+'px'});
    const box = card.getBoundingClientRect();
    // Prefer the space below, then above, then beside a tall instrument panel.
    let x = left, y = bottom + margin;
    if (y + box.height > height - margin) {
        if (top >= box.height + 2*margin) y = top - box.height - margin;
        else if (right + box.width + 2*margin <= width) { x = right + margin; y = top; }
        else if (left >= box.width + 2*margin) { x = left - box.width - margin; y = top; }
    }
    card.style.left = Math.max(margin,Math.min(x,width-box.width-margin))+'px';
    card.style.top = Math.max(margin,Math.min(y,height-box.height-margin))+'px';
}

function showStep(i) {
    index = i;
    const step = stops[index];
    tour.querySelector('#tour-count').textContent = '사용 안내  '+(index+1)+' / '+stops.length;
    tour.querySelector('#tour-title').textContent = step.title;
    tour.querySelector('#tour-copy').textContent = step.copy;
    previous.disabled = index === 0;
    next.textContent = index === stops.length-1 ? '완료' : '다음';
    step.element.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
    const rect = step.element.getBoundingClientRect();
    const needed = card.offsetHeight + 20;
    if (rect.top < needed && innerHeight - rect.bottom < needed &&
        Math.max(rect.left, innerWidth - rect.right) < card.offsetWidth + 20) {
        window.scrollBy({top: rect.top - 12, behavior:'instant'});
    }
    positionTour();
}
start.addEventListener('click', () => {
    initialScroll = window.scrollY;
    stops = tourStops.map(([selector,title,copy]) => ({
        element:document.querySelector(selector),title,copy
    })).filter(step => step.element?.getBoundingClientRect().height > 0);
    tour.showModal();
    showStep(0);
});
previous.addEventListener('click', () => showStep(index-1));
next.addEventListener('click', () => index === stops.length-1 ? tour.close() : showStep(index+1));
tour.querySelector('#tour-stop').addEventListener('click', () => tour.close());
tour.addEventListener('keydown', event => {
    if (event.key === 'ArrowLeft' && index) { event.preventDefault(); showStep(index-1); }
    if (event.key === 'ArrowRight') { event.preventDefault(); next.click(); }
});
tour.addEventListener('close', () => {
    start.focus({preventScroll:true});
    window.scrollTo({top:initialScroll,behavior:'instant'});
});
window.addEventListener('resize',positionTour);
window.addEventListener('scroll',positionTour,{passive:true});
