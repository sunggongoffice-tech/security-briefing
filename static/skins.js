(() => {
    const root = document.documentElement;
    const storageKey = 'issue-collector-skin';
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    try {
        if (localStorage.getItem(storageKey) === 'sf') root.dataset.skin = 'sf';
    } catch {
        // A blocked storage setting should not prevent changing this page's theme.
    }

    document.addEventListener('DOMContentLoaded', () => {
        const controls = document.querySelector('.skin-switch');
        const buttons = controls.querySelectorAll('[data-skin-option]');
        const orbit = document.querySelector('.orbit');
        let scene;
        let requested = false;
        let midnightTimer;
        const seoulDay = new Intl.DateTimeFormat('en-CA', {
            timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
        });
        function markToday() {
            clearTimeout(midnightTimer);
            const now = Date.now();
            const today = seoulDay.format(now);
            document.querySelectorAll('.article-meta time[datetime]').forEach((time, index) => {
                const title = time.parentElement.previousElementSibling.lastElementChild;
                const published = Date.parse(time.dateTime);
                const match = Number.isFinite(published) && seoulDay.format(published) === today;
                title.classList.toggle('today-signal', match);
                if (match) title.style.setProperty('--signal-delay', (-index * 1.73) % 9 + 's');
            });
            const day = 86400000;
            midnightTimer = setTimeout(markToday, day - (now + 9 * 3600000) % day + 50);
        }
        markToday();
        document.addEventListener('visibilitychange', () => { if (!document.hidden) markToday(); });

        function syncScene() {
            const visible = root.dataset.skin === 'sf' && !document.hidden;
            if (visible && orbit && !requested) {
                requested = true;
                import('/static/orbit.js').then(({ createOrbit }) => {
                    scene = createOrbit(orbit);
                    syncScene();
                }).catch(() => {
                    // The static orbit remains visible when WebGL or a module is unavailable.
                });
            }
            scene?.update(visible, visible && !motion.matches);
        }

        function selectSkin(skin) {
            root.dataset.skin = skin;
            for (const button of buttons) {
                button.setAttribute('aria-pressed', String(button.dataset.skinOption === skin));
            }
            syncScene();
        }

        for (const button of buttons) {
            button.addEventListener('click', () => {
                const skin = button.dataset.skinOption;
                selectSkin(skin);
                try { localStorage.setItem(storageKey, skin); } catch { /* Storage may be disabled. */ }
            });
        }
        selectSkin(root.dataset.skin || 'briefing');
        controls.hidden = false;
        document.addEventListener('visibilitychange', syncScene);
        motion.addEventListener('change', syncScene);
    });
})();
