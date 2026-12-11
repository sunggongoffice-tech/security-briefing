(() => {
    const heading = document.querySelector('main h1');
    if (!heading) return;
    const indicator = document.createElement('small');
    indicator.className = 'presence-count';
    indicator.title = '최근 3분 동안 화면을 본 PC 수입니다. 여러 탭은 한 대로 셉니다.';
    indicator.textContent = '함께 보는 중 · 확인 중';
    heading.insertAdjacentElement('afterend', indicator);
    let busy = false;
    async function refresh() {
        if (document.hidden || busy) return;
        busy = true;
        try {
            const response = await fetch('/presence', {method: 'POST', cache: 'no-store'});
            if (!response.ok) throw new Error();
            const count = await response.text();
            indicator.textContent = '함께 보는 중 · ' + count + '대';
        } catch {
            indicator.textContent = '열람 수 확인 불가';
        } finally {
            busy = false;
        }
    }
    refresh();
    setInterval(refresh, 60000);
    document.addEventListener('visibilitychange', refresh);
})();
