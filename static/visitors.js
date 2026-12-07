// 관측창 방문객: 클릭한 곳에 UFO가 워프해 들어왔다 나가고, 가끔 우주복 차림의 강아지·고양이·사람이 렌즈 앞을 떠 간다.
(() => {
    const root = document.documentElement;
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const SVG = 'xmlns="http://www.w3.org/2000/svg"';

    const UFO = `<svg ${SVG} viewBox="0 0 96 60">
        <ellipse cx="48" cy="52" rx="20" ry="4" fill="#8ff7ff" opacity=".25"/>
        <path d="M30 28a18 17 0 0 1 36 0z" fill="#bff3ff" opacity=".85"/>
        <path d="M37 22a11 9 0 0 1 9-7" stroke="#fff" stroke-width="2.5" fill="none" stroke-linecap="round" opacity=".8"/>
        <circle cx="48" cy="24" r="5" fill="#8be07a"/><circle cx="46.3" cy="23" r="1.2" fill="#123"/><circle cx="49.8" cy="23" r="1.2" fill="#123"/>
        <ellipse cx="48" cy="33" rx="44" ry="11" fill="#9aa8b6"/>
        <ellipse cx="48" cy="30" rx="40" ry="7" fill="#d7e0e8"/>
        <g class="ufo-lights"><circle cx="22" cy="35" r="3" fill="#ffd36e"/><circle cx="36" cy="38" r="3" fill="#ff8fb1"/>
        <circle cx="48" cy="39" r="3" fill="#ffd36e"/><circle cx="60" cy="38" r="3" fill="#8ff7ff"/><circle cx="74" cy="35" r="3" fill="#ffd36e"/></g>
    </svg>`;

    const FACES = {
        dog: `<ellipse cx="44" cy="44" rx="8" ry="14" fill="#8a5a3b" transform="rotate(18 44 44)"/>
              <ellipse cx="76" cy="44" rx="8" ry="14" fill="#8a5a3b" transform="rotate(-18 76 44)"/>
              <circle cx="60" cy="48" r="17" fill="#d9a46c"/><ellipse cx="60" cy="56" rx="9" ry="7" fill="#f3d6b0"/>
              <circle cx="53" cy="45" r="2.4" fill="#222"/><circle cx="67" cy="45" r="2.4" fill="#222"/>
              <ellipse cx="60" cy="53" rx="3.2" ry="2.4" fill="#222"/><path d="M57 58q3 3 6 0" stroke="#222" stroke-width="1.5" fill="none"/>
              <path d="M58 60q2 5 4 0" fill="#ff7a8f"/>`,
        cat: `<path d="M44 40l3-17 11 11z" fill="#f2a65a"/><path d="M76 40l-3-17-11 11z" fill="#f2a65a"/>
              <circle cx="60" cy="48" r="17" fill="#f2a65a"/><path d="M52 36q8 4 16 0" stroke="#d98336" stroke-width="2" fill="none"/>
              <ellipse cx="53" cy="46" rx="2.3" ry="3.2" fill="#2b2b2b"/><ellipse cx="67" cy="46" rx="2.3" ry="3.2" fill="#2b2b2b"/>
              <path d="M58 52h4l-2 2.5z" fill="#ff8fa3"/><path d="M60 54.5q-3 3-5 1M60 54.5q3 3 5 1" stroke="#7a4a2a" stroke-width="1.3" fill="none"/>
              <path d="M47 52h-9M47 55l-8 2M73 52h9M73 55l8 2" stroke="#fff" stroke-width="1"/>`,
        human: `<path d="M44 44q2-17 16-17t16 17q-6-8-16-7t-16 7" fill="#4a3222"/>
              <circle cx="60" cy="49" r="15" fill="#f6cfa8"/>
              <circle cx="54" cy="48" r="2.1" fill="#2b2b2b"/><circle cx="66" cy="48" r="2.1" fill="#2b2b2b"/>
              <ellipse cx="50" cy="54" rx="3" ry="1.8" fill="#ff9e9e" opacity=".6"/><ellipse cx="70" cy="54" rx="3" ry="1.8" fill="#ff9e9e" opacity=".6"/>
              <path d="M55 55q5 5 10 0" stroke="#8a4a3a" stroke-width="1.8" fill="none" stroke-linecap="round"/>`,
    };

    function astronaut(kind) {
        return `<svg ${SVG} viewBox="0 0 120 150">
            <rect x="34" y="66" width="52" height="46" rx="18" fill="#e9eef3"/><rect x="28" y="70" width="10" height="34" rx="5" fill="#cfd8e0"/>
            <path d="M38 74q-22 4-26 22" stroke="#e9eef3" stroke-width="13" stroke-linecap="round" fill="none"/>
            <path d="M82 74q22-8 28-26" stroke="#e9eef3" stroke-width="13" stroke-linecap="round" fill="none"/>
            <circle cx="12" cy="97" r="7" fill="#ffb36b"/><circle cx="110" cy="47" r="7" fill="#ffb36b"/>
            <path d="M48 108q-6 18-2 30M72 108q8 16 14 26" stroke="#e9eef3" stroke-width="15" stroke-linecap="round" fill="none"/>
            <ellipse cx="46" cy="140" rx="10" ry="6" fill="#9aa8b6"/><ellipse cx="88" cy="136" rx="10" ry="6" fill="#9aa8b6" transform="rotate(-25 88 136)"/>
            <rect x="50" y="80" width="20" height="12" rx="3" fill="#7fd3e6"/><circle cx="55" cy="86" r="2" fill="#ff6b6b"/><circle cx="62" cy="86" r="2" fill="#ffd36e"/>
            <circle cx="60" cy="47" r="30" fill="#0f2a3a" opacity=".35"/>
            ${FACES[kind]}
            <circle cx="60" cy="47" r="30" fill="none" stroke="#e9eef3" stroke-width="5"/>
            <path d="M40 30a24 24 0 0 1 16-10" stroke="#fff" stroke-width="4" stroke-linecap="round" fill="none" opacity=".75"/>
        </svg>`;
    }

    const rand = (min, max) => min + Math.random() * (max - min);

    function spawnUfo(layer, x, y) {
        if (layer.querySelectorAll('.ufo').length >= 5) return;
        const ufo = document.createElement('div');
        ufo.className = 'ufo';
        ufo.style.left = x + 'px';
        ufo.style.top = y + 'px';
        ufo.innerHTML = `<i class="warp-ring"></i><div class="ufo-body">${UFO}</div>`;
        layer.append(ufo);
        const calm = motion.matches;
        const ring = ufo.firstElementChild, body = ufo.lastElementChild;
        const flash = () => ring.animate([{ transform: 'scale(.2)', opacity: .9 }, { transform: 'scale(1.6)', opacity: 0 }],
            { duration: 450, easing: 'ease-out' });
        const warpIn = calm
            ? [{ opacity: 0 }, { opacity: 1 }]
            : [{ transform: 'scale(.05,3)', opacity: 0, filter: 'brightness(3)' },
               { transform: 'scale(1.25,.8)', opacity: 1, offset: .7 }, { transform: 'scale(1)', filter: 'none' }];
        const warpOut = calm
            ? [{ opacity: 1 }, { opacity: 0 }]
            : [{ transform: 'scale(1)' }, { transform: 'scale(1.3,.7)', offset: .3 },
               { transform: 'translateY(-40px) scale(.04,3)', opacity: 0, filter: 'brightness(3)' }];
        if (!calm) flash();
        ufo.animate(warpIn, { duration: 420, easing: 'cubic-bezier(.2,1.4,.4,1)' });
        const bob = calm ? null : body.animate(
            [{ transform: 'translateY(-5px) rotate(-4deg)' }, { transform: 'translateY(5px) rotate(4deg)' }],
            { duration: 1400, direction: 'alternate', iterations: Infinity, easing: 'ease-in-out' });
        setTimeout(() => {
            if (!calm) flash();
            ufo.animate(warpOut, { duration: 380, easing: 'ease-in', fill: 'forwards' }).finished
                .then(() => { bob?.cancel(); ufo.remove(); });
        }, rand(2600, 3800));
    }

    function spawnDrifter(layer, viewport) {
        const kind = ['dog', 'cat', 'human'][Math.floor(Math.random() * 3)];
        const drifter = document.createElement('div');
        drifter.className = 'drifter';
        drifter.innerHTML = astronaut(kind);
        layer.append(drifter);
        const width = viewport.clientWidth, height = viewport.clientHeight;
        const size = height * rand(.42, .6);  // close to the lens: big and slightly out of focus
        drifter.style.width = size * .8 + 'px';
        drifter.style.height = size + 'px';
        const leftToRight = Math.random() < .5;
        const from = leftToRight ? -size : width + size * .2;
        const to = leftToRight ? width + size * .2 : -size;
        const y0 = rand(-.1, .55) * height, y1 = y0 + rand(-.25, .25) * height;
        const spin = rand(-40, 40);
        drifter.animate([
            { transform: `translate(${from}px,${y0}px) rotate(${-spin}deg) scale(.92)` },
            { transform: `translate(${(from + to) / 2}px,${(y0 + y1) / 2 - height * .05}px) rotate(0deg) scale(1.05)` },
            { transform: `translate(${to}px,${y1}px) rotate(${spin}deg) scale(.95)` },
        ], { duration: rand(15000, 22000), easing: 'linear' }).finished.then(() => drifter.remove());
    }

    document.addEventListener('DOMContentLoaded', () => {
        const viewport = document.querySelector('.viewport');
        if (!viewport) return;
        const layer = document.createElement('div');
        layer.className = 'visitors';
        layer.setAttribute('aria-hidden', 'true');
        viewport.append(layer);
        const visible = () => root.dataset.skin === 'sf' && !document.hidden && viewport.offsetParent !== null;

        viewport.addEventListener('click', (event) => {
            if (!visible()) return;
            const box = viewport.getBoundingClientRect();
            spawnUfo(layer, event.clientX - box.left, event.clientY - box.top);
        });

        (function schedule() {
            setTimeout(() => {
                if (visible() && !motion.matches && !layer.querySelector('.drifter')) spawnDrifter(layer, viewport);
                schedule();
            }, rand(14000, 32000));
        })();
    });
})();
