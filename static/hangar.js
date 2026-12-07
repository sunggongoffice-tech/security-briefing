(() => {
    const bay = document.querySelector('.shelf a[aria-current] .dock-view');
    if (!bay) return;
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    canvas.className = 'hangar-scene';
    bay.prepend(canvas);
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const duration = 10.4;  // launch ends at 4.2s; the sneaking stowaway uses the rest
    let frame, previous, lastPaint, elapsed = 0, visible = true;
    const smooth = x => {x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};
    function poly(points,fill,outline) {
        ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
        ctx.closePath();ctx.fillStyle=fill;ctx.fill();
        if(outline){ctx.strokeStyle=outline;ctx.lineWidth=.65;ctx.stroke();}
    }
    function lamp(x,y,r,color) {
        const g=ctx.createRadialGradient(x,y,0,x,y,r);
        g.addColorStop(0,color);g.addColorStop(1,'transparent');ctx.fillStyle=g;ctx.fillRect(x-r,y-r,2*r,2*r);
    }
    function engine(x,y,power,t) {
        ctx.save();ctx.translate(x,y);
        const length=6+power*(18+2*Math.sin(t*19));
        const jet=ctx.createLinearGradient(0,0,length,0);
        jet.addColorStop(0,'#ddffff');jet.addColorStop(.24,'#73dfff');jet.addColorStop(1,'#2e99ff00');
        poly([[0,-2.8],[length,-4],[length*.72,0],[length,2],[0,3]],jet);
        lamp(1,0,5+9*power,'#68dfffaa');ctx.restore();
    }
    // A stowaway that waited for the ship to leave: tiptoes in, freezes and glances around, then bolts.
    function alien(t) {
        const u = t - 4.4;
        if (u < 0 || u > 6) return;
        let x, pace, look = 0, crouch = 0;
        if (u < 2.4) { x = 300 - 120 * smooth(u / 2.4); pace = u * 2.2; }
        else if (u < 4.4) {
            x = 180; pace = 0; crouch = smooth((u - 2.4) / .25);
            // Turn to the viewer, glance back over the shoulder, then face the way out.
            look = smooth((u - 2.5) / .2) - 2 * smooth((u - 3.1) / .2) + smooth((u - 3.8) / .2);
        } else { x = 180 - 240 * Math.pow((u - 4.4) / 1.6, 1.6); pace = u * 7; crouch = .4; }
        const step = Math.sin(pace * Math.PI), lift = Math.max(0, step), lift2 = Math.max(0, -step);
        const y = 106 - 2.5 * Math.max(lift, lift2) + 3 * crouch;
        ctx.save();
        lamp(x + 2, 98, 34, '#7fe0d655');
        ctx.fillStyle = 'rgba(3,10,14,.6)';ctx.beginPath();ctx.ellipse(x + 3, 108, 26, 3.4, 0, 0, Math.PI * 2);ctx.fill();
        ctx.translate(x, y);ctx.scale(2.1, 2.1);  // big enough to read in the small dock card
        ctx.lineCap = 'round';ctx.lineJoin = 'round';
        // Tail sways behind, legs tiptoe with high knees.
        ctx.strokeStyle = '#4b6b75';ctx.lineWidth = 2.2;ctx.beginPath();ctx.moveTo(8, -12);
        ctx.quadraticCurveTo(20, -10 + 3 * Math.sin(t * 5), 26, -18 + 2 * Math.sin(t * 4));ctx.stroke();
        ctx.strokeStyle = '#5a7c86';ctx.lineWidth = 2;
        for (const [k, l] of [[-1, lift], [1, lift2]]) {
            ctx.beginPath();ctx.moveTo(2 + 2 * k, -11);ctx.lineTo(5 + 3 * k - 5 * l, -6 - 5 * l);ctx.lineTo(2 + 3 * k - 3 * l, -l * 3);ctx.stroke();
        }
        // Hunched body, glossy like wet carapace.
        const shell = ctx.createLinearGradient(-6, -26, 8, -8);
        shell.addColorStop(0, '#9cc7cc');shell.addColorStop(.45, '#3c5864');shell.addColorStop(1, '#1a2830');
        ctx.fillStyle = shell;ctx.beginPath();ctx.ellipse(1, -15, 7.5, 5.5, -.55 + .25 * crouch, 0, Math.PI * 2);ctx.fill();
        ctx.strokeStyle = '#c8fbffcc';ctx.lineWidth = .8;ctx.stroke();
        // Sneaky raised claws.
        ctx.strokeStyle = '#6a8e98';ctx.lineWidth = 1.6;
        ctx.beginPath();ctx.moveTo(-3, -17);ctx.lineTo(-9, -15 - 2 * lift);ctx.lineTo(-11, -19 - 2 * lift);ctx.stroke();
        ctx.beginPath();ctx.moveTo(-1, -16);ctx.lineTo(-7, -11 - 2 * lift2);ctx.lineTo(-10, -14 - 2 * lift2);ctx.stroke();
        // Long swept-back head that turns toward the viewer while it checks for witnesses.
        const turn = Math.max(-1, Math.min(1, look));
        ctx.save();ctx.translate(-5, -22 + crouch);ctx.rotate(-.35 + .25 * turn);
        const head = ctx.createLinearGradient(-4, -6, 14, 4);
        head.addColorStop(0, '#b4dde0');head.addColorStop(.35, '#456470');head.addColorStop(1, '#1a2830');
        ctx.fillStyle = head;ctx.beginPath();ctx.ellipse(5 - 2 * Math.abs(turn), -2, 10 - 3 * Math.abs(turn), 4.6, .2, 0, Math.PI * 2);ctx.fill();
        ctx.strokeStyle = '#c8fbffcc';ctx.lineWidth = .8;ctx.stroke();
        ctx.strokeStyle = '#9fc4c855';ctx.lineWidth = .7;ctx.beginPath();ctx.ellipse(6, -3.4, 6, 1.6, .2, Math.PI, Math.PI * 1.9);ctx.stroke();
        const blink = (u > 3.45 && u < 3.55) ? .15 : 1;
        const ex = -3 + 2.2 * turn;
        for (const dx of [0, 3.1]) {
            lamp(ex + dx, -2.2, 4.5, '#b8ff7aaa');
            ctx.fillStyle = '#c9ff8a';ctx.beginPath();ctx.ellipse(ex + dx, -2.2, 1.05, 1.35 * blink, 0, 0, Math.PI * 2);ctx.fill();
        }
        ctx.restore();
        // A bead of sweat while it freezes in place.
        if (u > 2.6 && u < 4.4) {
            ctx.fillStyle = 'rgba(160,220,255,' + (.9 * Math.min(1, (u - 2.6) * 3)) + ')';
            ctx.beginPath();ctx.ellipse(-12, -29 + 4 * ((u - 2.6) % .9), 1, 1.5, 0, 0, Math.PI * 2);ctx.fill();
        }
        ctx.restore();
    }
    function paint(t) {
        const w=canvas.clientWidth,h=canvas.clientHeight;
        if(!w || !h)return;
        const ratio=Math.min(devicePixelRatio||1,2);
        if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
            canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
        }
        ctx.setTransform(canvas.width/280,0,0,canvas.height/124,0,0);
        ctx.clearRect(0,0,280,124);
        const lift=smooth((t-.65)/1.5);
        const launch=Math.max(0,Math.min(1,(t-2.45)/1.35));
        const thrust=.12+.70*smooth((t-.25)/.95)+.9*smooth((t-2.1)/.5);
        const taxi=5*lift+295*launch*launch;
        const wall=ctx.createLinearGradient(0,0,0,124);
        wall.addColorStop(0,'#101821');wall.addColorStop(.6,'#314352');wall.addColorStop(.62,'#18242c');wall.addColorStop(1,'#394650');
        ctx.fillStyle=wall;ctx.fillRect(0,0,280,124);
        for(let x=12;x<280;x+=43){
            poly([[x,0],[x+5,0],[x+19,55],[x+16,76],[x+13,55]],'#182630','#455460');
            ctx.fillStyle='#91c4cc';ctx.fillRect(x+9,11,17,1.5);
        }
        for(let x=-50;x<330;x+=29){
            ctx.strokeStyle='#66808a60';ctx.beginPath();ctx.moveTo(x,124);ctx.lineTo(140+(x-140)*.45,76);ctx.stroke();
        }
        for(let x=10;x<270;x+=18){
            const signal=Math.max(0,1-Math.abs(x-(295-(t-2.1)*220))/34)*smooth((t-2.1)/.15);
            ctx.fillStyle=signal>.2?'#ffe4ae':'#f3ad6a';ctx.fillRect(x,110,7,1.4);
            if(signal>.2) lamp(x+3,110,6*signal,'#ffa85c88');
        }
        alien(t);
        if (launch===1) return;
        lamp(151-taxi,90,29+lift*8,'#72cddd38');
        ctx.fillStyle='rgba(3,10,14,'+(.65-lift*.24)+')';ctx.beginPath();ctx.ellipse(138-taxi,95,69-8*lift,5+lift*2,-.06,0,Math.PI*2);ctx.fill();
        ctx.save();ctx.translate(-taxi,-17*lift-36*launch*launch);ctx.translate(137,77);ctx.rotate(.035*lift+.13*launch);ctx.translate(-137,-77);
        // Rear wing, twin tails and the far engine sit behind the fuselage.
        poly([[136,65],[158,40],[181,34],[170,55],[177,60]],'#80919a','#c1c9c7');
        poly([[168,58],[175,34],[185,30],[184,54]],'#3e5364','#9ab0bc');
        engine(188,60,thrust,t);
        poly([[152,62],[174,53],[189,54],[190,62],[174,68]],'#516674','#9baab0');
        // Main landing legs extend as the ship approaches the deck.
        const gear=7*(1-lift);
        for(const [x,y] of [[85,85],[158,79]]){
            ctx.strokeStyle='#98a7ac';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+3,y+gear);ctx.stroke();
            ctx.fillStyle='#101b22';ctx.fillRect(x-1,y+gear,9,3);
        }
        const hull=ctx.createLinearGradient(0,58,5,89);hull.addColorStop(0,'#bdc7c8');hull.addColorStop(.48,'#8798a2');hull.addColorStop(.54,'#526572');hull.addColorStop(1,'#243746');
        poly([[44,84],[67,74],[94,64],[130,59],[171,55],[184,63],[163,74],[87,86],[57,88]],hull,'#acb9bd');
        poly([[53,84],[88,77],[111,76],[91,82]],'#c68f59');
        // Framed turquoise canopy, mounted forward of the wings.
        poly([[76,74],[88,64],[101,58],[113,59],[119,65],[105,70]],'#192d39','#c3cece');
        poly([[81,72],[90,64],[99,61],[95,68]],'#8ed5dd');
        poly([[99,68],[103,61],[111,61],[115,64],[108,66]],'#3e8a9b');
        poly([[115,73],[143,65],[186,93],[174,97],[140,88]],'#788b95','#b5c2c6');
        poly([[129,75],[142,70],[175,91],[163,88]],'#465c6b');
        poly([[168,88],[176,91],[181,94],[175,95]],'#e1a86c');
        poly([[159,70],[166,43],[176,40],[173,65]],'#6d808c','#b5c2c4');
        poly([[168,48],[174,45],[173,49],[167,52]],'#d7a165');
        poly([[143,73],[155,63],[183,62],[192,65],[190,72],[159,79]],'#415460','#9eabb0');
        ctx.fillStyle='#1d303c';ctx.fillRect(186,65,5,7);engine(191,68,thrust,t);
        ctx.restore();
    }
    function tick(now){
        elapsed=Math.min(duration,elapsed+(now-previous)/1000);
        previous=now;
        if(now-lastPaint>=32 || elapsed===duration){paint(elapsed);lastPaint=now;}
        if(elapsed<duration) frame=requestAnimationFrame(tick);
    }
    function sync(){
        cancelAnimationFrame(frame);
        if(!visible || document.hidden || document.documentElement.dataset.skin!=='sf')return;
        if(motion.matches){paint(0);return;}
        paint(elapsed);
        previous=lastPaint=performance.now();
        if(elapsed<duration)frame=requestAnimationFrame(tick);
    }
    new ResizeObserver(sync).observe(canvas);
    new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;sync();}).observe(bay);
    new MutationObserver(sync).observe(document.documentElement,{attributes:true,attributeFilter:['data-skin']});
    motion.addEventListener('change',sync);document.addEventListener('visibilitychange',sync);sync();
})();
