(() => {
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    for (const bay of document.querySelectorAll('.model-bay')) {
        const canvas = bay.querySelector('canvas'), ctx = canvas.getContext('2d');
        if (!ctx) continue;
        const gem = bay.dataset.provider === 'gemini';
        const ink = gem ? '173,161,255' : '106,238,230';
        const readout = document.createElement('strong');
        bay.querySelector('.projector').append(readout);
        let frame, phase = .27;
        function draw() {
            const width = canvas.clientWidth, height = canvas.clientHeight;
            if (!width || !height) return;
            const dpi = Math.min(devicePixelRatio || 1,2);
            if(canvas.width !== Math.round(width*dpi) || canvas.height !== Math.round(height*dpi)) {
                canvas.width = Math.round(width*dpi); canvas.height = Math.round(height*dpi);
            }
            ctx.setTransform(dpi,0,0,dpi,0,0);
            ctx.clearRect(0,0,width,height);
            const cx = width/2, cy = height*.43, scale = Math.min(height*.29,width*.21);
            function project([x,y,z]) {
                const u=x*Math.cos(phase)-z*Math.sin(phase), v=x*Math.sin(phase)+z*Math.cos(phase);
                return [cx+u*scale,cy+(y*.92+v*.32)*scale];
            }
            function wire(points,alpha,fill=false) {
                ctx.beginPath();
                points.forEach((pt,i)=>{const [x,y]=project(pt);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);});
                ctx.strokeStyle='rgba('+ink+','+alpha+')';ctx.lineWidth=1.1;
                if(fill){ctx.closePath();ctx.fillStyle='rgba('+ink+',.08)';ctx.fill();}
                ctx.stroke();
            }
            const base=height*.83;
            const light=ctx.createLinearGradient(0,cy,0,base);
            light.addColorStop(0,'rgba('+ink+',0)');light.addColorStop(1,'rgba('+ink+',.17)');
            ctx.fillStyle=light;ctx.beginPath();ctx.moveTo(cx-scale*1.4,cy);ctx.lineTo(cx+scale*1.4,cy);ctx.lineTo(cx+scale*.52,base);ctx.lineTo(cx-scale*.52,base);ctx.fill();
            for(const r of [1,.79,.49]){
                ctx.beginPath();ctx.ellipse(cx,base,scale*1.45*r,scale*.22*r,0,0,2*Math.PI);
                ctx.strokeStyle='rgba('+ink+','+(.32*r)+')';ctx.stroke();
            }
            ctx.shadowBlur=5;ctx.shadowColor='rgba('+ink+',.65)';
            if(gem){
                const ring=Array.from({length:6},(_,i)=>[Math.cos(i*Math.PI/3)*.81,0,Math.sin(i*Math.PI/3)*.81]);
                ring.forEach((p,i)=>{const q=ring[(i+1)%6];wire([[0,-1.1,0],p,q],.72,true);wire([[0,1.1,0],p,q],.48,true);});
                wire([[0,-.7,0],[.42,0,0],[0,.72,0],[-.42,0,0],[0,-.7,0]],.82);
            } else {
                for(let plane=0;plane<3;plane++){
                    const ring=[];
                    for(let i=0;i<=80;i++){
                        const a=i*Math.PI/40, u=Math.cos(a),v=Math.sin(a);
                        ring.push(plane===0?[u,.25*v,v]:plane===1?[.63*u-.5*v,.78*u+.4*v,.65*v]:[-.5*u+.67*v,.82*u+.35*v,.64*v]);
                    }
                    wire(ring,.78-plane*.13);
                }
                ctx.beginPath();ctx.arc(cx,cy,3.5,0,2*Math.PI);ctx.fillStyle='#eaffff';ctx.fill();
            }
            ctx.shadowBlur=0;
        }
        function update(animate) {
            const checked=bay.querySelector(':checked');
            readout.textContent=checked?.value==='__custom__' ? (bay.querySelector('[maxlength]').value || '직접 입력') : (checked?.value || '기본 모델');
            cancelAnimationFrame(frame);
            if(!animate || motion.matches){draw();return;}
            const start=performance.now(),from=phase;
            function rotate(now){const t=Math.min(1,(now-start)/550);phase=from+1.15*(1-(1-t)**3);draw();if(t<1)frame=requestAnimationFrame(rotate);}
            frame=requestAnimationFrame(rotate);
        }
        bay.addEventListener('change',()=>update(true));
        bay.querySelector('[maxlength]').addEventListener('input',()=>{bay.querySelector('[value="__custom__"]').checked=true;update(false);});
        new ResizeObserver(draw).observe(canvas);
        update(false);
    }
    document.addEventListener('submit',event=>{
        const form=event.target;
        if (!form.matches('.account-row form')) return;
        const row=form.closest('.account-row');
        row.querySelectorAll('button').forEach(button=>button.disabled=true);
        row.querySelector('[role=status]').textContent=form.action.includes('/install/')?'설치 중입니다. 완료될 때까지 기다려 주세요.':'계정 연결 상태를 확인하고 있습니다.';
    });
})();
