import * as T from './three.module.min.js';

const banner = document.querySelector('.station-banner');
if (banner) setup(banner);

function setup(header) {
    const canvas = header.querySelector('.station-scene');
    let unavailable=false;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    let scene, drawScene, fire, renderer, frame, last=0, elapsed=0, visible=true;
    const active = () => visible && !document.hidden && document.documentElement.dataset.skin==='sf';
    function build() {
        const gl = canvas.getContext('webgl2',{alpha:false,antialias:true,powerPreference:'low-power'});
        if (!gl) return false;
        renderer = new T.WebGLRenderer({canvas,context:gl,antialias:true});
        renderer.setPixelRatio(Math.min(devicePixelRatio||1,1.6));
        scene=new T.Scene();scene.background=new T.Color(0x08121e);
        const camera=new T.OrthographicCamera(-4,4,2,-2,.1,60);
        camera.position.z=10;
        const station=new T.Group();station.rotation.set(1.12,-.12,.29,'ZYX');scene.add(station);
        const ring=new T.Group(), core=new T.Group();station.add(ring,core);
        const metal=new T.MeshStandardMaterial({color:0xa4b6bb,metalness:.52,roughness:.46});
        const dark=new T.MeshStandardMaterial({color:0x455665,metalness:.45,roughness:.6});
        const copper=new T.MeshStandardMaterial({color:0xf2a168,metalness:.35,roughness:.55});
        const glass=new T.MeshBasicMaterial({color:0xb5ffff});
        function mesh(parent,geometry,material) {
            const m=new T.Mesh(geometry,material);parent.add(m);return m;
        }
        function hoop(radius,thickness,z,material) {
            mesh(ring,new T.TorusGeometry(radius,thickness,8,112),material).position.z=z;
        }
        hoop(1.32,.105,0,dark);hoop(1.32,.038,.14,metal);hoop(1.32,.043,-.13,metal);hoop(1.18,.023,.05,copper);
        const housing=new T.BoxGeometry(.148,.19,.21), windowPanel=new T.BoxGeometry(.083,.013,.036);
        for(let i=0;i<52;i++){
            const a=i*2*Math.PI/52,r=1.32;
            const unit=mesh(ring,housing,i%9===0?copper:metal);
            unit.rotation.z=a-Math.PI/2;unit.position.set(r*Math.cos(a),r*Math.sin(a),0);
            const lamp=mesh(ring,windowPanel,i%4===0?copper:glass);
            lamp.rotation.copy(unit.rotation);lamp.position.set(1.422*Math.cos(a),1.422*Math.sin(a),.01);
        }
        for(let i=0;i<3;i++){
            const a=i*2*Math.PI/3;const arm=mesh(ring,new T.BoxGeometry(.97,.06,.07),dark);
            arm.position.set(.76*Math.cos(a),.76*Math.sin(a),0);arm.rotation.z=a;
        }
        mesh(core,new T.IcosahedronGeometry(.31,0),metal);
        const mast=mesh(core,new T.CylinderGeometry(.075,.13,.96,8),dark);mast.rotation.x=Math.PI/2;
        const cap=mesh(core,new T.OctahedronGeometry(.11),glass);cap.position.z=.51;
        scene.add(new T.HemisphereLight(0xd1f0ff,0x52606c,2.1));
        const sun=new T.DirectionalLight(0xffcc9d,3.4);sun.position.set(-4,5,4);scene.add(sun);

        const stars=[];
        let seed=42;const random=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
        for(let i=0;i<1250;i++)stars.push((random()-.5)*32,(random()-.5)*7,-8-random());
        const starGeo=new T.BufferGeometry();starGeo.setAttribute('position',new T.Float32BufferAttribute(stars,3));
        scene.add(new T.Points(starGeo,new T.PointsMaterial({color:0xa7b7c8,size:.013})));
        const uniforms={t:{value:0}};
        const planet=mesh(scene,new T.SphereGeometry(5.7,80,48),new T.ShaderMaterial({
            uniforms,vertexShader:`varying vec3 n;void main(){n=normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
            fragmentShader:`varying vec3 n; uniform float t;
            float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
            float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1.,0.)),f.x),mix(h(i+vec2(0.,1.)),h(i+1.),f.x),f.y);}
            void main(){vec3 v=normalize(n);vec2 p=vec2(atan(v.x,v.z)*3.+t*.036,v.y*13.);
            float a=noise(p*2.),b=noise(p*4.+a*2.);float bands=.5+.5*sin(p.y*5.+3.*a+1.5*b+t*.12);
            vec3 c=mix(vec3(.09,.13,.20),vec3(.64,.48,.35),.25+.5*bands+.2*b);
            float rim=pow(1.-max(v.z,0.),4.);c*=.4+.63*max(dot(v,normalize(vec3(-.5,.8,.6))),0.);c+=vec3(.62,.44,.27)*rim;
            gl_FragColor=vec4(c,1.);}`
        }));
        const rays=new T.Raycaster(), shields=[], shots=[];
        function erase(obj){scene.remove(obj);obj.geometry.dispose();obj.material.dispose();}
        function ripple(at){
            const material=new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,
                uniforms:{impact:{value:at.clone().sub(station.position).normalize()},age:{value:0}},
                vertexShader:`varying vec3 n;void main(){n=normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
                fragmentShader:`varying vec3 n;uniform vec3 impact;uniform float age;
                    void main(){float d=length(normalize(n)-impact);float edge=exp(-36.*abs(d-age*1.7));
                    float halo=.32*exp(-6.*d);float alpha=(edge+halo)*max(0.,1.-age/.55);
                    gl_FragColor=vec4(.34,.9,1.,alpha);}`});
            const wave=mesh(scene,new T.SphereGeometry(1.53*station.scale.x,48,32),material);
            wave.position.copy(station.position);
            shields.push({wave,age:0});
        }
        fire=(event)=>{
            const rect=canvas.getBoundingClientRect(), nx=(event.clientX-rect.left)/rect.width*2-1,ny=1-(event.clientY-rect.top)/rect.height*2;
            scene.updateMatrixWorld(true);camera.updateMatrixWorld(true);
            rays.setFromCamera({x:nx,y:ny},camera);
            const hit=rays.intersectObjects(station.children,true)[0];
            const origin=new T.Vector3(-camera.right*.55,-2.15,3.5);
            const aim=rays.ray.at(10,new T.Vector3());
            const end=hit?hit.point.clone():origin.clone().addScaledVector(aim.clone().sub(origin),3.5);
            if(hit){
                const towards=end.clone().sub(origin).normalize();
                new T.Ray(origin,towards).intersectSphere(new T.Sphere(station.position,1.53*station.scale.x),end);
            }
            const delta=end.clone().sub(origin);
            const beam=mesh(scene,new T.CylinderGeometry(.014,.022,1,8),new T.MeshBasicMaterial({color:0xffc28c,transparent:true,depthWrite:false}));
            beam.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),delta.clone().normalize());
            if(shots.length>=8)erase(shots.shift().beam);
            shots.push({origin,end,delta,beam,hit:!!hit,travel:0,length:delta.length()});
            schedule();
        };
        drawScene=(dt)=>{
            const w=header.clientWidth,h=header.clientHeight;
            const aspect=w/h;camera.left=-2*aspect;camera.right=2*aspect;camera.updateProjectionMatrix();
            // Frame the ring by banner width so the wide desktop composition stays imposing.
            const compact = w < 650;
            station.position.set(aspect * (compact ? 1.20 : .78), .32, 0);
            station.scale.setScalar(Math.min(3.1, aspect * (compact ? .82 : .70)));
            planet.position.set(aspect*.95,-6.15,-6.4);
            ring.rotation.z=elapsed*.11;core.rotation.z=-elapsed*.27;uniforms.t.value=elapsed;
            for(let i=shields.length-1;i>=0;i--){const s=shields[i];s.age+=dt;s.wave.material.uniforms.age.value=s.age;
                if(s.age>.55){erase(s.wave);shields.splice(i,1);}}
            for(let i=shots.length-1;i>=0;i--){
                const s=shots[i];s.travel+=dt*15;
                const head=Math.min(1,s.travel/s.length),tail=Math.max(0,(s.travel-.8)/s.length);
                s.beam.scale.y=Math.max(.001,(head-tail)*s.length);s.beam.position.copy(s.origin).addScaledVector(s.delta,(head+tail)/2);
                if(!s.hit)s.beam.material.opacity=Math.min(1,(1-head)*4);
                if(s.travel>=s.length){if(s.hit)ripple(s.end);erase(s.beam);shots.splice(i,1);}
            }
            renderer.render(scene,camera);
            return shots.length+shields.length;
        };
        header.classList.add('webgl-ready');
        return true;
    }
    function tick(now){
        frame=0;if(!active())return;
        const dt=Math.min((now-last)/1000,.06);
        if(dt>=1/32 || reduced.matches){
            last=now;if(!reduced.matches)elapsed+=dt;
            const effects=drawScene(dt);if(reduced.matches && !effects)return;
        }
        schedule();
    }
    function schedule(){if(!frame && active())frame=requestAnimationFrame(tick);}
    function sync(){
        cancelAnimationFrame(frame);frame=0;if(!active())return;
        if(unavailable)return;
        if(!renderer && !build()){unavailable=true;return;}
        renderer.setSize(header.clientWidth,header.clientHeight,false);last=performance.now();drawScene(0);schedule();
    }
    header.addEventListener('click',e=>{if(active() && fire && !e.target.closest('button,a'))fire(e);});
    canvas.addEventListener('webglcontextlost',()=>{header.classList.remove('webgl-ready');cancelAnimationFrame(frame);frame=0;fire=null;visible=false;});
    new ResizeObserver(sync).observe(header);
    new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;sync();}).observe(header);
    new MutationObserver(sync).observe(document.documentElement,{attributes:true,attributeFilter:['data-skin']});
    reduced.addEventListener('change',sync);document.addEventListener('visibilitychange',sync);
    sync();
}
