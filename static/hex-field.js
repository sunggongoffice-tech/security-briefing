(() => {
    const surface = document.createElement('canvas');
    surface.className = 'hex-field';
    surface.setAttribute('aria-hidden', 'true');
    const ctx = surface.getContext('2d');
    if (!ctx) return;
    document.body.append(surface);

    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const radius = 25;
    const width = Math.sqrt(3) * radius;
    const height = 1.5 * radius;
    const outline = new Path2D();
    for (let i = 0; i < 6; i++) {
        const angle = Math.PI * (i / 3 - 1 / 6);
        const x = radius * Math.cos(angle);
        const y = radius * Math.sin(angle);
        if (i === 0) outline.moveTo(x, y);
        else outline.lineTo(x, y);
    }
    outline.closePath();

    let pointer, burst, frame = 0, lastBurst = -Infinity;
    let viewWidth = 0, viewHeight = 0, scale = 1;
    const enabled = () => document.documentElement.dataset.skin === 'sf' && !reduced.matches && !document.hidden;

    function clear() {
        cancelAnimationFrame(frame);
        frame = 0;
        pointer = burst = undefined;
        ctx.clearRect(0, 0, viewWidth, viewHeight);
    }
    function size() {
        clear();
        viewWidth = window.innerWidth;
        viewHeight = window.innerHeight;
        scale = Math.min(window.devicePixelRatio || 1, 1.5);
        surface.width = Math.ceil(viewWidth * scale);
        surface.height = Math.ceil(viewHeight * scale);
        ctx.setTransform(scale, 0, 0, scale, 0, 0);
    }
    function draw(now) {
        frame = 0;
        ctx.clearRect(0, 0, viewWidth, viewHeight);
        if (!enabled()) return;
        if (pointer && now - pointer.at > 850) pointer = undefined;
        if (burst && now - burst.at > 720) burst = undefined;
        if (!pointer && !burst) return;
        const progress = burst ? Math.max(0, (now - burst.at) / 720) : 0;
        if (burst) {
            ctx.fillStyle = 'rgba(255,180,111,' + (.075 * Math.sin(Math.min(1, progress * 3) * Math.PI)) + ')';
            ctx.fillRect(0, 0, viewWidth, viewHeight);
        }
        const spread = 130;
        const ymin = burst ? -1 : Math.floor((pointer.y - spread) / height) - 1;
        const ymax = burst ? Math.ceil(viewHeight / height) : Math.ceil((pointer.y + spread) / height);
        const xmin = burst ? -1 : Math.floor((pointer.x - spread) / width) - 1;
        const xmax = burst ? Math.ceil(viewWidth / width) : Math.ceil((pointer.x + spread) / width);
        for (let row = ymin; row <= ymax; row++) {
            for (let col = xmin; col <= xmax; col++) {
                const x = (col + (row & 1) * .5) * width;
                const y = row * height;
                const near = pointer ? Math.max(0, 1 - Math.hypot(x-pointer.x, y-pointer.y)/spread)
                    * Math.min(1, Math.max(0, (850-now+pointer.at)/530)) : 0;
                const wave = burst ? Math.max(0, 1-Math.abs(Math.hypot(x-burst.x,y-burst.y)-burst.reach*progress)/95)
                    * (1-.6*progress) : 0;
                if (near + wave < .025) continue;
                ctx.save();
                ctx.translate(x,y);
                const intensity = (.74 + .26*Math.cos(row*5+col*3));
                const rgb = wave > near ? '255,181,108' : '116,215,226';
                ctx.strokeStyle = 'rgba('+rgb+','+((near*.31+wave*.47)*intensity)+')';
                ctx.fillStyle = 'rgba('+rgb+','+((near*.047+wave*.07)*intensity)+')';
                ctx.fill(outline);
                ctx.stroke(outline);
                ctx.restore();
            }
        }
        frame = requestAnimationFrame(draw);
    }
    function redraw() { if (!frame) frame = requestAnimationFrame(draw); }
    function pulse(x,y) {
        const now = performance.now();
        if (!enabled() || now-lastBurst < 850) return;
        lastBurst = now;
        burst = {x,y,at:now,reach:Math.hypot(Math.max(x,viewWidth-x), Math.max(y,viewHeight-y))+70};
        redraw();
    }
    window.addEventListener('pointermove', event => {
        if (!enabled() || event.pointerType === 'touch') return;
        pointer = {x:event.clientX,y:event.clientY,at:performance.now()};
        redraw();
    }, {passive:true});
    // Continue the selection effect in the destination document without delaying navigation.
    const transitionKey = 'issue-collector-selection';
    document.addEventListener('click', event => {
        const item = event.target.closest('a[href],button,summary');
        if (!item || !enabled() || event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        const rect = item.getBoundingClientRect();
        const x = event.detail ? event.clientX : rect.left + rect.width/2;
        const y = event.detail ? event.clientY : rect.top + rect.height/2;
        const dock = item.matches('.shelf a');
        if (dock && item.hasAttribute('aria-current')) return;
        if (!dock) pulse(x,y);
        if (item.tagName === 'A' && item.origin === location.origin && !item.target &&
            (item.pathname !== location.pathname || item.search !== location.search)) {
            try { sessionStorage.setItem(transitionKey, JSON.stringify({dock,url:item.pathname+item.search,x:x/viewWidth,y:y/viewHeight,time:Date.now()})); } catch {}
        }
    });
    size();
    window.addEventListener('resize',size);
    reduced.addEventListener('change',clear);
    document.addEventListener('visibilitychange',clear);
    new MutationObserver(() => { if (!enabled()) clear(); }).observe(document.documentElement,{attributes:true,attributeFilter:['data-skin']});
    try {
        const next = JSON.parse(sessionStorage.getItem(transitionKey));
        sessionStorage.removeItem(transitionKey);
        if (next && next.url === location.pathname+location.search && Date.now()-next.time < 3000 && enabled()) {
            if (next.dock && document.querySelector('.shelf a[aria-current]')) {
                const archive = document.querySelector('main.archive');
                archive.classList.add('dock-arrival');
                setTimeout(() => archive.classList.remove('dock-arrival'), 650);
            } else {
                pulse(next.x*viewWidth,next.y*viewHeight);
            }
        }
    } catch {}
})();
