import * as THREE from './three.module.min.js';

export function createOrbit(container) {
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('webgl2', { alpha: true, antialias: true, powerPreference: 'low-power' });
    if (!context) return;

    const renderer = new THREE.WebGLRenderer({ canvas, context });
    renderer.setClearColor(0, 0);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
    const scene = new THREE.Scene();
    const camera = new THREE.Camera();
    const uniforms = { aspect: { value: 1 }, seconds: { value: 0 } };
    const material = new THREE.ShaderMaterial({
        uniforms,
        vertexShader: `
            varying vec2 screen;
            void main() {
                screen = uv * 2.0 - 1.0;
                gl_Position = vec4(position.xy, 0.0, 1.0);
            }`,
        fragmentShader: `
            varying vec2 screen;
            uniform float aspect;
            uniform float seconds;

            float hash(vec2 p) {
                return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
            }
            float noise(vec2 p) {
                vec2 i = floor(p), f = fract(p);
                f = f * f * (3.0 - 2.0 * f);
                return mix(mix(hash(i), hash(i+vec2(1,0)), f.x),
                           mix(hash(i+vec2(0,1)), hash(i+1.0), f.x), f.y);
            }
            vec3 blackHole(vec2 p, vec3 color) {
                float r = length(p), angle = atan(p.y,p.x);
                float halo = exp(-3.9*abs(r-.43));
                float shadow = smoothstep(.387,.405,r);
                color *= .08 + .92*shadow;
                color += vec3(.19,.068,.02)*halo*halo*shadow;
                // Lensed far side of the disc, with differential rotation in its filaments.
                float phase = angle + .09*seconds + 4.0*r;
                float grain = noise(vec2(sin(phase)*5.0 + r*37.0,cos(phase)*5.0));
                float ridges = .56+.44*sin(r*270.0+grain*5.0+sin(phase*7.0));
                float arch = exp(-23.0*abs(r-.434))*(.55+.45*sin(angle));
                color += shadow*arch*(.35+1.4*ridges)*vec3(1.0,.47,.17);
                color += vec3(1.0,.83,.57)*exp(-140.0*abs(r-.406))*.85;
                // Near side crosses the shadow. The hot inner edge fades into dusty outer rings.
                vec2 disc = vec2(p.x,p.y/.145);
                float dr = length(disc);
                float mask = smoothstep(.36,.44,dr)*(1.0-smoothstep(.7,1.6,dr));
                float front = smoothstep(-.025,.012,-p.y) + (1.0-smoothstep(-.025,.012,-p.y))*shadow;
                float flow = noise(vec2(dr*17.0+seconds*.11, atan(disc.y,disc.x)*3.0));
                float bands = .6+.4*sin(dr*150.0+flow*6.0);
                color += vec3(1.15,.56,.20)*mask*front*(.45+.9*bands)*(.6+flow);
                color += vec3(.6,.21,.07)*exp(-abs(p.y)*22.0)*exp(-abs(p.x)*1.9);
                return color;
            }
            vec3 planet(vec2 p, bool ringed, vec3 sky) {
                vec2 q = p / (ringed ? .46 : .6);
                float r = length(q);
                vec3 tint = ringed ? vec3(.99,.62,.25) : vec3(.22,.69,.98);
                vec3 color = sky + tint*.22*exp(-18.0*abs(r-1.0));
                if (r < 1.0) {
                    vec3 n = vec3(q,sqrt(max(0.,1.-r*r)));
                    float lon = atan(n.x,n.z) + .044*seconds;
                    vec2 surface = vec2(lon*2.8,n.y*4.);
                    float terrain = noise(surface)*.6 + noise(surface*3.9)*.3 + noise(surface*14.)*.1;
                    vec3 albedo = ringed
                        ? mix(vec3(.35,.16,.08),vec3(1.,.77,.48),.5+.5*sin(n.y*36.+terrain*6.))
                        : mix(vec3(.025,.15,.34),vec3(.48,.88,.95),smoothstep(.43,.59,terrain));
                    float cloud = noise(surface*2. + vec2(0.,terrain*4.));
                    albedo = mix(albedo,vec3(.91,.97,1.),smoothstep(.62,.84,cloud)*.75);
                    float daylight = dot(n,normalize(vec3(-.8,.55,.24)));
                    color = albedo*(.05+1.45*max(daylight,0.))
                        + tint*pow(1.-n.z,3.)*(.16+max(daylight,0.));
                }
                if (ringed) {
                    float ring = length(vec2(p.x,p.y*4.8));
                    float band = smoothstep(.57,.63,ring)*(1.-smoothstep(.94,1.09,ring));
                    if (p.y < 0. || r > 1.) color = mix(color,tint*(.62+.28*sin(ring*210.)),band*.85);
                }
                return color;
            }
            void main() {
                vec2 view = screen * vec2(aspect, 1.0) / min(aspect, 1.08);
                vec2 sky = (view + vec2(seconds*.023, seconds*.003)) * 84.;
                float stars = smoothstep(.96,1.,hash(floor(sky)))*exp(-12.*length(fract(sky)-.5));
                vec3 background = vec3(.019,.03,.049) + stars * vec3(.65,.82,1.);
                float voyage = seconds/15. + .5;
                float phase = fract(voyage), body = mod(floor(voyage),3.);
                vec2 p = view - vec2((.5-phase)*2.5,.1+.16*sin(phase*3.14));
                p = mat2(.978,-.208,.208,.978)*p / (.8+.27*phase);
                vec3 subject = body < 1.5 ? planet(p,body>.5,background) : blackHole(p,background);
                vec3 color = mix(background,subject,smoothstep(0.,.15,phase)*(1.-smoothstep(.84,1.,phase)));
                color += vec3(.022,.016,.011)*(hash(gl_FragCoord.xy)-.5);
                gl_FragColor = vec4(1.0-exp(-1.8*max(color,0.0)),1.0);
            }`,
        depthTest: false, depthWrite: false,
    });
    scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material));
    let visible = false;
    let animated = false;
    let frame = 0;
    let lastTime = 0;
    let elapsed = 0;
    let contextLost = false;

    let litBody = -1;
    function draw() {
        uniforms.seconds.value = elapsed;
        // Same schedule as the shader: blue planet, ringed planet, black hole. visitors.js tints its rim light with it.
        const body = Math.floor(elapsed / 15 + .5) % 3;
        if (body !== litBody) {
            litBody = body;
            container.parentElement?.style.setProperty('--scene-light', ['#8cc8ff', '#ffb57a', '#ff9b52'][body]);
        }
        renderer.render(scene, camera);
        container.classList.add('is-rendered');
    }

    function tick(now) {
        if (lastTime) elapsed += Math.min((now - lastTime) / 1000, .1);
        lastTime = now;
        draw();
        frame = requestAnimationFrame(tick);
    }

    function refresh() {
        cancelAnimationFrame(frame);
        lastTime = 0;
        const { clientWidth: width, clientHeight: height } = container;
        if (!visible || contextLost || !width || !height) return;
        renderer.setSize(width, height, false);
        uniforms.aspect.value = width / height;
        draw();
        if (animated) frame = requestAnimationFrame(tick);
    }

    canvas.addEventListener('webglcontextlost', () => {
        contextLost = true;
        container.classList.remove('is-rendered');
        refresh();
    });
    canvas.addEventListener('webglcontextrestored', () => {
        contextLost = false;
        refresh();
    });
    container.append(canvas);
    new ResizeObserver(refresh).observe(container);
    return {
        update(nextVisible, nextAnimated) {
            visible = nextVisible;
            animated = nextAnimated;
            refresh();
        },
    };
}

