import * as THREE from 'three';

const TAU = Math.PI * 2;
const statusColors = {running:'#54ffbb', blocked:'#ff5577', idle:'#93a7bf', review:'#ffc35f', ready:'#5cdcff', todo:'#aa91fd'};
const clamp = THREE.MathUtils.clamp;
const vec = (x,y,z) => new THREE.Vector3(x,y,z);

// Batch the architecture and small console details, not the moving parts.
function blocks(parent) {
  const batches = [[],[]];
  function box(x,y,z,w,h,d,color,lit=false,angle=0) {
    const matrix = new THREE.Matrix4().makeRotationY(angle).scale(vec(w,h,d)).setPosition(x,y,z);
    batches[+lit].push({matrix,color});
  }
  function bake() {
    batches.forEach((items,i) => {
      if (!items.length) return;
      const material = i ? new THREE.MeshBasicMaterial() : new THREE.MeshStandardMaterial({roughness:.57,metalness:.32});
      const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(),material,items.length);
      items.forEach(({matrix,color},j) => {
        mesh.setMatrixAt(j,matrix);
        mesh.setColorAt(j,new THREE.Color(color));
      });
      parent.add(mesh);
    });
  }
  return {box,bake};
}

function mesh(parent,geometry,material,x,y,z) {
  const obj = new THREE.Mesh(geometry,material);
  obj.position.set(x,y,z);
  parent.add(obj);
  return obj;
}
export function haloTexture() {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const ctx = canvas.getContext('2d');
  const gradient = ctx.createRadialGradient(64,64,0,64,64,64);
  for (const [r,a] of [[0,1],[.22,.54],[.52,.14],[1,0]]) gradient.addColorStop(r,`rgba(255,255,255,${a})`);
  ctx.fillStyle = gradient;
  ctx.fillRect(0,0,128,128);
  return new THREE.CanvasTexture(canvas);
}
function glow(parent,map,color,x,y,z,size,opacity) {
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({map,color,opacity,blending:THREE.AdditiveBlending,depthWrite:false}));
  sprite.position.set(x,y,z);
  sprite.scale.setScalar(size);
  parent.add(sprite);
  return sprite;
}

function district(scene) {
  const {box,bake} = blocks(scene);
  let seed = 71;
  const rand = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (let i=0;i<105;i++) {
    const a = i*2.4, r = 10+rand()*16;
    const x = Math.sin(a)*r, z = Math.cos(a)*r;
    const top = rand()*6-7, w = .8+rand()*1.65;
    const tint = ['#285476','#29395b','#344685','#513769'][i%4];
    box(x,top-9,z,w,18,w,0x0c1628);
    box(x,top+.22,z,w*.66,.44,w*.66,0x162340);
    if (i%3===0) {
      box(x,top+1,z,.055,2,.055,0x334566);
      box(x,top+2,z,.09,.09,.09,0xff527f,true);
    }
    for (let row=0;row<22;row++) {
      if (rand()<.4) continue;
      box(x,top-.3-row*.39,z,w+.015,.045,w+.015,tint,true);
    }
    box(x+w*.38,top-2,z+w*.502,.065,3.8,.035,i%5?tint:0x338eb9,true);
  }
  // Stacked, chamfered deck with a recessed cyan light seam.
  for (const [y,r,h,color,lit] of [[-.94,6.65,1.1,0x0b1122],[-.54,7.1,.52,0x1b304c],[-.27,7.12,.065,0x48cde6,true],[-.12,7.22,.24,0x22344d]]) {
    const material = lit ? new THREE.MeshBasicMaterial({color}) : new THREE.MeshStandardMaterial({color,metalness:.48,roughness:.62});
    mesh(scene,new THREE.CylinderGeometry(r,r-.08,h,12),material,0,y,0);
  }
  for (let i=-6;i<=6;i++) {
    const span = Math.sqrt(6.78**2-i*i)*2;
    box(i,.005,0,.014,.009,span,0x101d32);
    box(0,.005,i,span,.009,.014,0x101d32);
  }
  for (let i=0;i<96;i++) {
    const a = i*TAU/96, x = Math.sin(a), z = Math.cos(a);
    box(x*6.73,.022,z*6.73,.24,.026,i%8?.055:.26,i%8?0x426184:0x89eeff,true,a);
    if(i%8===4) {
      box(x*6.93,.085,z*6.93,1.92,.17,.27,0x364663,false,a);
      box(x*6.93,.176,z*6.93,1.36,.016,.065,0x77d9ff,true,a);
      box(x*6.94,-.56,z*6.94,1.76,.41,.23,0x22334e,false,a);
    }
  }
  bake();
}

export function station(index,agent,map) {
  const root = new THREE.Group();
  const pod = new THREE.Group();
  const a = (index-1)*TAU/7-.24;
  const x = index ? 4.63*Math.cos(a) : 0, z = index ? 4.63*Math.sin(a) : 0;
  pod.position.set(x,0,z);
  pod.rotation.y = .24+(index ? -.32*Math.sign(x) : 0);
  if (!index) pod.scale.setScalar(1.17);
  root.add(pod);
  const color = agent.color;
  const neon = new THREE.MeshBasicMaterial({color});
  const shell = new THREE.MeshStandardMaterial({color:0x344968,metalness:.55,roughness:.4});
  const {box,bake} = blocks(pod);
  for (const [y,r,h,mat] of [[.095,1.84,.16,shell],[.187,1.78,.032,neon],[.27,1.76,.135,shell]]) {
    mesh(pod,new THREE.CylinderGeometry(r,r,h,8),mat,0,y,0);
  }
  mesh(pod,new THREE.RingGeometry(1.55,1.58,48),neon,0,.342,0).rotation.x=-Math.PI/2;
  const dark = 0x0b1426, steel = 0x526987, white = 0xc2d8ea;
  // Backplane, split terminals, rack vents and input deck.
  box(0,.96,-.5,2.52,.14,1.02,steel);
  box(0,.89,.015,2.36,.045,.04,color,true);
  for (const s of [-1,1]) {
    box(s*1.03,.63,-.52,.34,.58,.77,dark);
    for(let j=0;j<4;j++) box(s*1.03,.47+j*.1,-.126,.21,.028,.025,j===3?color:steel,true);
    box(s*.61,1.27,-.82,.105,.5,.13,steel);
    box(s*.61,1.74,-.79,1.2,.88,.125,dark);
    box(s*.61,1.74,-.72,1.09,.75,.02,color,true);
    box(s*.61,1.735,-.702,1.04,.68,.02,0x102138,true);
    box(s*.61,1.74,-.859,.74,.046,.022,color,true);
    for (let j=0;j<8;j++) {
      const v = .13+.37*Math.abs(Math.sin(index+j*1.3));
      if (s>0) box(.21+j*.11,1.46+v/2,-.684,.069,v,.02,j===4?0xffffff:color,true);
      else box(-1.06+v*.68,1.99-j*.073,-.684,v*1.36,.026,.02,j%3?color:0x98c7ef,true);
    }
    box(s*.83,1.05,-.26,.49,.04,.31,dark);
    for(let j=0;j<4;j++) box(s*.83+(j-1.5)*.098,1.08,-.26,.059,.021,.18,j%2?color:steel,true);
  }
  // El monitor identifica la especialidad, no muestra datos privados.
  const panel=document.createElement('canvas');panel.width=512;panel.height=320;
  const ctx=panel.getContext('2d');ctx.fillStyle='#091324';ctx.fillRect(0,0,512,320);
  ctx.fillStyle=color;ctx.font='bold 46px monospace';ctx.fillText(agent.name.toUpperCase(),26,64);
  ctx.font='bold 32px monospace';ctx.fillStyle='#e0f1ff';
  const topics=['PLAN / EQUIPO','VENTAS / KPI','APPS / UI','PHP / LARAVEL','API / CORE','INFRA / SRE','CI/CD / SEC','DOCS / MAPAS'];
  ctx.fillText(topics[index],26,122);ctx.fillStyle=color;
  for(let j=0;j<5;j++)ctx.fillRect(26,160+j*28,90+((j+index)*83)%350,10);
  const display=mesh(pod,new THREE.PlaneGeometry(1.04,.68),new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(panel)}),-.61,1.735,-.65);
  const hands=[-1,1].map(s=>mesh(pod,new THREE.BoxGeometry(.21,.18,.2),new THREE.MeshStandardMaterial({color:dark}),s*.44,1.1,.045));
  const scan=mesh(pod,new THREE.BoxGeometry(1.03,.025,.018),neon,.61,1.44,-.65);
  // Ceramic courier with a floating visor, articulated arms and ear transceivers.
  box(0,.53,.65,.61,.34,.48,dark);
  box(0,.95,.65,.67,.65,.47,white);
  box(0,1,.9,.45,.29,.06,dark);
  box(0,1,.942,.26,.055,.03,color,true);
  for (const s of [-1,1]) {
    box(s*.24,.61,.94,.23,.26,.42,steel);
    box(s*.43,1.06,.59,.19,.39,.28,color);
    box(s*.44,.98,.28,.16,.16,.51,white);

  }
  const head = new THREE.Group();
  pod.add(head);
  head.position.set(0,1.61,.64);
  const face = blocks(head);
  face.box(0,0,0,.84,.59,.64,color,true);
  face.box(0,.312,0,.63,.055,.48,white);
  face.box(0,-.01,.333,.76,.37,.075,dark);
  for(const s of [-1,1]) {
    face.box(s*.16,0,.38,.085,.16,.025,color,true);
    face.box(s*.46,0,0,.115,.32,.36,dark);
    face.box(s*.526,0,0,.025,.21,.21,color,true);
    if (!index || s===(index%2?1:-1)) {
      face.box(s*.32,.43,0,.042,.32,.042,steel);
      face.box(s*.32,.61,0,.095,.095,.095,color,true);
    }
  }
  face.bake(); bake();
  const aura = glow(pod,map,color,0,1.68,-.49,3.6,.29);
  glow(pod,map,color,0,.22,1.33,2.1,.3);
  let curve, pulse;
  if(index) {
    curve = new THREE.CatmullRomCurve3([vec(0,.1,0),vec(x*.4,.11,z*.4),vec(x*.55-z*.066,.105,z*.55+x*.066),vec(x*.7,.11,z*.7),vec(x,.1,z)]);
    mesh(root,new THREE.TubeGeometry(curve,30,.089,8),new THREE.MeshStandardMaterial({color:dark}),0,0,0);
    mesh(root,new THREE.TubeGeometry(curve,30,.033,6),neon,0,.074,0);
    pulse = mesh(root,new THREE.SphereGeometry(.091,10,8),new THREE.MeshBasicMaterial({color:0xffffff}),0,0,0);
    glow(pulse,map,color,0,0,0,.95,1);
  }
  return {root,pod,head,hands,display,scan,aura,curve,pulse,anchor:pod.localToWorld(vec(0,2.62,.42)),color};
}

// Search alternating lanes around each projected anchor. Eight 26px chips
// always fit in a 500px viewport, even when the camera lines them up.
function placeLabels(pods,camera,width,height,selected) {
  const used = [];
  const w = clamp(Math.floor((width-32)/3),86,132);
  for(const p of pods) {
    const point = p.anchor.clone().project(camera);
    const x = clamp(Math.round((point.x+1)*width/2-w/2),6,width-w-6);
    const top = Math.round((1-point.y)*height/2)-26;
    let y = clamp(top,6,height-32);
    const free = y => used.every(pos => Math.abs(pos.x-x)>=w+4 || Math.abs(pos.y-y)>=30);
    for(let step=1;!free(y);step++) {
      const dy = Math.ceil(step/2)*30*(step%2?-1:1);
      y = clamp(clamp(top,6,height-32)+dy,6,height-32);
    }
    used.push({x,y});
    const b = p.button;
    b.style.width = `${w}px`;
    b.style.transform = `translate(${x}px,${y}px)`;
    b.style.borderColor = p.id===selected ? p.color : `color-mix(in srgb, ${p.color} 55%, transparent)`;
    b.style.background = p.id===selected?'#223650':'#08111ff2';
    b.setAttribute('aria-pressed',String(p.id===selected));
  }
}

export function mount(container,agents,onPick) {
  Object.assign(container.style,{position:'relative',overflow:'hidden',background:'#080e1a'});
  const renderer = new THREE.WebGLRenderer({antialias:true});
  const canvas = renderer.domElement;
  Object.assign(canvas.style,{position:'absolute',inset:'0',touchAction:'none',cursor:'grab'});
  container.append(canvas);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x080e1a);
  scene.fog = new THREE.Fog(0x080e1a,32,54);
  scene.add(new THREE.HemisphereLight(0xddeeff,0x657bff,1.65));
  const key = new THREE.DirectionalLight(0xb3eaff,2.2);
  key.position.set(5,9,4);
  const rim = new THREE.DirectionalLight(0xad77ff,3);
  rim.position.set(-6,4,-7);
  scene.add(key,rim);
  district(scene);
  const camera = new THREE.OrthographicCamera(-1,1,1,-1,.1,95);
  const map = haloTexture();
  const pods = [];
  let width,height,selected,angle=.24,zoom=1;
  function frame() {
    width = Math.max(1,container.clientWidth);
    height = Math.max(1,container.clientHeight);
    renderer.setPixelRatio(Math.min(devicePixelRatio,2));
    renderer.setSize(width,height);
    view();
  }
  function view() {
    const target = pods.find(p => p.id===selected)?.pod.position.clone() || vec(0,0,0);
    target.y=selected?1.3:.57;
    for(const p of pods){
      const hide=selected && selected!==p.id;
      p.button.style.opacity=hide?'0':'1';p.button.style.pointerEvents=hide?'none':'auto';p.button.tabIndex=hide?-1:0;
      p.root.visible=!hide;
    }
    const scale = Math.min(width/15.8,height/12.35)*zoom;
    camera.right = width/(2*scale); camera.left = -camera.right;
    camera.top = height/(2*scale); camera.bottom = -camera.top;
    camera.position.set(23*Math.sin(angle),selected?10:20,23*Math.cos(angle)).add(target);
    camera.lookAt(target);
    camera.updateProjectionMatrix(); camera.updateMatrixWorld();
    if(width>=150 && height>=260) placeLabels(pods,camera,width,height,selected);
  }
  function release(root) {
    root.removeFromParent();
    root.traverse(obj => {
      if(obj.isInstancedMesh) obj.dispose();
      if(!obj.isSprite) obj.geometry?.dispose();
      if(!obj.isSprite)obj.material?.map?.dispose();
      obj.material?.dispose();
    });
  }
  let working=null,lit=null;
  function illuminate(id){
    lit=id;
    for(const p of pods){
      const on=!id||p.id===id;
      p.display.visible=on;
      p.button.dataset.lit=String(on);
      p.button.style.filter=on?'none':'grayscale(1) brightness(.68)';
      p.button.style.boxShadow=on?`0 0 16px ${p.color}80`:'none';
      p.root.traverse(o=>{
        if(o.isSprite){o.visible=on;return}
        const m=o.material;if(!m)return;
        if(!m.userData.original)m.userData.original=m.color.clone();
        m.color.copy(m.userData.original);
        if(!on)m.color.setRGB(.13,.13,.13);
        if(o.instanceColor){
          const buf=o.instanceColor.array;
          if(!o.userData.original)o.userData.original=buf.slice();
          buf.set(o.userData.original);
          if(!on)for(let i=0;i<buf.length;i+=3){const g=(buf[i]+buf[i+1]+buf[i+2])/3;buf[i]=buf[i+1]=buf[i+2]=g}
          o.instanceColor.needsUpdate=true;
        }
      });
    }
  }
  function update(list,active=list.find(a=>a.status==='running')?.id??null) {
    const count = Math.min(8,list.length);
    while(pods.length>count) {
      const p = pods.pop();
      release(p.root); p.button.remove();
    }
    list.slice(0,count).forEach((agent,i) => {
      let p = pods[i];
      if(!p || p.color!==agent.color) {
        const button = p?.button || document.createElement('button');
        if(p) release(p.root);
        else {
          button.type='button';
          button.style.cssText='position:absolute;left:0;top:0;height:26px;box-sizing:border-box;display:flex;align-items:center;justify-content:center;gap:7px;border:1px solid;border-radius:8px;padding:0 9px;box-shadow:0 4px 12px #0007;font:600 12px system-ui;color:#eef6ff;cursor:pointer;white-space:nowrap';
          const dot = document.createElement('span');
          dot.style.cssText='flex:none;width:7px;height:7px;border-radius:50%;background:currentColor;box-shadow:0 0 8px currentColor';
          const label = document.createElement('span');
          label.style.cssText='overflow:hidden;text-overflow:ellipsis';
          button.append(dot,label);
          button.onclick = () => onPick(pods[i].id);
          container.append(button);
        }
        p = pods[i] = {...station(i,agent,map),button};
        scene.add(p.root);
      }
      p.id = agent.id; p.status = agent.status;
      p.button.firstChild.style.color = statusColors[p.status];
      p.button.lastChild.textContent = agent.name;
      p.button.title = `${agent.name} · ${p.status==='running'?'En demostración':'Explorar'}`;
      p.button.setAttribute('aria-label',p.button.title);
    });
    if(active!==working){working=active;if(active)focus(active);else reset()}else{illuminate(selected||working);view()}
  }
  function focus(id) {
    if(!pods.some(p => p.id===id)) return;
    selected=id; illuminate(id);
    const p=pods.find(p=>p.id===id);
    angle=p.pod.rotation.y+.88;zoom=3.05;view();
  }
  function reset() { selected=undefined; illuminate(working); angle=.24; zoom=1; view(); }
  let drag;
  canvas.onpointerdown = e => {
    canvas.setPointerCapture(e.pointerId);
    drag = {x:e.clientX,y:e.clientY,angle}; canvas.style.cursor='grabbing';
  };
  canvas.onpointermove = e => {
    if(!drag) return;
    angle = drag.angle-(e.clientX-drag.x)*.008;
    view();
  };
  canvas.onpointerup = e => {
    if(!drag) return;
    const click = Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5;
    drag=null; canvas.style.cursor='grab';
    if(!click) return;
    const bounds = canvas.getBoundingClientRect();
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(2*(e.clientX-bounds.left)/bounds.width-1,1-2*(e.clientY-bounds.top)/bounds.height),camera);
    const hit = ray.intersectObjects(pods.map(p=>p.pod),true)[0];
    if(!hit) return;
    let node = hit.object;
    while(node && !pods.some(p=>p.pod===node)) node=node.parent;
    if(node) onPick(pods.find(p=>p.pod===node).id);
  };
  canvas.onpointercancel = () => { drag=null; canvas.style.cursor='grab'; };
  canvas.addEventListener('wheel',e => {
    e.preventDefault(); zoom=clamp(zoom*Math.exp(-e.deltaY*.001),.72,4.5); view();
  },{passive:false});
  frame(); update(agents,agents.find(a=>a.foreground)?.id??agents.find(a=>a.status==='running')?.id??null);
  const observer = new ResizeObserver(frame);
  observer.observe(container);
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function draw(ms) {
    if(!canvas.isConnected) {
      observer.disconnect(); release(scene); map.dispose(); renderer.dispose(); return;
    }
    const t = reduced.matches ? 0 : ms*.001;
    pods.forEach((p,i) => {
      const active = p.id===lit && p.status==='running';
      p.hands.forEach((hand,j)=>hand.position.y=1.13+(active?.065*Math.sin(t*13+j*3):0));
      p.scan.visible=active;p.scan.position.y=1.74+.3*Math.sin(t*2);
      p.head.rotation.x=active?.14+.07*Math.sin(t*3):0;
      const beat = Math.sin(t*(active?4:1.2)+i);
      p.head.position.y = 1.61+(active?beat*.038:0);
      p.head.rotation.y = active?Math.PI-.48+Math.sin(t*1.6+i)*.43:0;
      p.aura.material.opacity = active ? .43+beat*.15 : .23;
      if(p.pulse) {
        p.pulse.visible=active;
        p.curve.getPoint(.44+((t*.65+i*.17)%1)*.22,p.pulse.position);
        p.pulse.position.y=.24;
      }
    });
    renderer.render(scene,camera);
    requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
  return {update,focus,reset};
}
