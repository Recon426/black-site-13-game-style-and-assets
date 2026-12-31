import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {clone} from 'three/addons/utils/SkeletonUtils.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
const D=window.__DATA,$=id=>document.getElementById(id),V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z);
const rnd=(a,b)=>a+Math.random()*(b-a),pick=a=>a[Math.random()*a.length|0],clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),toward=(a,b,d)=>Math.abs(b-a)<=d?b:a+Math.sign(b-a)*d;
const bytes=k=>{const s=atob(D.files[k]),u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);return u};
const touch=matchMedia('(pointer:coarse)').matches;
// ---------------------------------------------------------------- settings from the Godot scripts
const WALK=3,SPRINT=5.2,CROUCH=1.6,ACC=12,REACH=2.4,MAG=7,FIRE_DELAY=.22,SLIDE_LOCK=.032;
const CUES={reload_tactical:[[.585,'reload_mag_out'],[1.48,'reload_mag_in']],reload_speed:[[.295,'reload_mag_out'],[.7,'reload_mag_in'],[.965,'reload_slide']],reload_slide_stop:[[.225,'reload_mag_out'],[.76,'reload_mag_in'],[1.155,'reload_slide']],mag_check:[[.325,'reload_mag_out'],[2.3,'reload_mag_in']],load_round:[[.14,'load_round']]};let empties=0;
let sens=.0022,vol=.9;
// ---------------------------------------------------------------- renderer
let R;try{R=new T.WebGLRenderer({antialias:!touch,powerPreference:'high-performance'})}catch(e){$('load').textContent='This browser has no WebGL, so the game cannot run here. Try Chrome, Edge or Firefox on a computer.';throw e}
R.toneMapping=T.ACESFilmicToneMapping;R.shadowMap.enabled=true;R.shadowMap.type=T.PCFShadowMap;R.autoClear=false;$('game').append(R.domElement);
const S=new T.Scene();S.background=new T.Color(.004,.005,.006);S.fog=new T.FogExp2(0x0a0d0e,.03);S.add(new T.AmbientLight(new T.Color(.42,.5,.56),.2));
const cam=new T.PerspectiveCamera(75,1,.05,80);cam.rotation.order='YXZ';S.add(cam);
const VS=new T.Scene(),vcam=new T.PerspectiveCamera(75,1,.02,5);const pm=new T.PMREMGenerator(R);VS.environment=pm.fromScene(new RoomEnvironment()).texture;
const vHemi=new T.HemisphereLight(0xcfe0e6,0x2a2420,1),vKey=new T.DirectionalLight(0xffffff,1);vKey.position.set(.2,1,.3);const vFlash=new T.PointLight(0xffbf66,0,3,1);VS.add(vHemi,vKey,vFlash);
let scale=Math.min(devicePixelRatio||1,touch?1.25:1.5);
function resize(){const w=innerWidth,h=innerHeight;R.setPixelRatio(scale);R.setSize(w,h);const f=w/h<1?88:75;for(const c of[cam,vcam]){c.aspect=w/h;c.fov=f;c.updateProjectionMatrix()}}
addEventListener('resize',resize);resize();
// ---------------------------------------------------------------- audio
let AC=null,master=null;const bufs={};
async function initAudio(){if(AC){AC.resume();return}const C=window.AudioContext||window.webkitAudioContext;if(!C)return;AC=new C();master=AC.createGain();master.gain.value=vol;master.connect(AC.destination);AC.resume();
  await Promise.all(Object.keys(D.files).filter(k=>k.endsWith('.mp3')).map(async k=>{try{bufs[k.slice(0,-4)]=await AC.decodeAudioData(bytes(k).buffer)}catch(e){console.warn('audio',k,e)}}));
  const b=bufs.abandoned_passages_loop;if(b){const n=AC.createBufferSource(),g=AC.createGain();n.buffer=b;n.loop=true;n.loopStart=.05;n.loopEnd=b.duration-.06;g.gain.value=.22;n.connect(g).connect(master);n.start()}}
const db=d=>10**(d/20);
function sound(name,{d=0,rate=1,at=null}={}){if(!AC||!bufs[name])return;const n=AC.createBufferSource(),g=AC.createGain();n.buffer=bufs[name];n.playbackRate.value=rate;g.gain.value=db(d);n.connect(g);
  if(at){const p=AC.createPanner();p.panningModel='HRTF';p.distanceModel='inverse';p.refDistance=3;p.maxDistance=40;p.rolloffFactor=1.2;const q=at.clone();p.positionX?(p.positionX.value=q.x,p.positionY.value=q.y,p.positionZ.value=q.z):p.setPosition(q.x,q.y,q.z);g.connect(p).connect(master)}else g.connect(master);n.start()}
function listener(){if(!AC)return;const l=AC.listener,p=cam.position,f=V(0,0,-1).applyQuaternion(cam.quaternion);if(l.positionX){l.positionX.value=p.x;l.positionY.value=p.y;l.positionZ.value=p.z;l.forwardX.value=f.x;l.forwardY.value=f.y;l.forwardZ.value=f.z;l.upY.value=1;l.upZ.value=0}else{l.setPosition(p.x,p.y,p.z);l.setOrientation(f.x,f.y,f.z,0,1,0)}}
// ---------------------------------------------------------------- level
const boxes=[],lamps=[],lib={},texs={};let door,ghouls=[],pickups=[],start=V(),arms;
class Box{constructor(m,size,tag){this.h=V(...size).multiplyScalar(.5);this.tag=tag;this.on=true;this.set(m)}
  set(m){this.m=m.clone();this.i=m.clone().invert();this.c=V().setFromMatrixPosition(m);this.rad=Math.hypot(this.h.x,this.h.z);const e=m.elements;const ey=Math.abs(e[1])*this.h.x+Math.abs(e[5])*this.h.y+Math.abs(e[9])*this.h.z;this.y0=this.c.y-ey;this.y1=this.c.y+ey}}
const _v=V(),_a=V(),_b=V();
function rayBox(o,d,b,max){_a.copy(o).applyMatrix4(b.i);_b.copy(d).transformDirection(b.i);let t0=0,t1=max,ax=-1,sg=0;for(let k=0;k<3;k++){const p=_a.getComponent(k),v=_b.getComponent(k),h=b.h.getComponent(k);if(Math.abs(v)<1e-8){if(Math.abs(p)>h)return null;continue}let a=(-h-p)/v,c=(h-p)/v,s=-1;if(a>c){[a,c]=[c,a];s=1}if(a>t0){t0=a;ax=k;sg=s}if(c<t1)t1=c;if(t0>t1)return null}if(ax<0)return null;const n=V();n.setComponent(ax,sg);return{t:t0,n:n.transformDirection(b.m)}}
function rayWorld(o,d,max,withPickups){let best=null;for(const b of boxes){if(!b.on)continue;const h=rayBox(o,d,b,best?best.t:max);if(h&&(!best||h.t<best.t))best={...h,box:b}}if(withPickups)for(const p of pickups){if(p.gone)continue;const h=rayBox(o,d,p.box,best?best.t:max);if(h&&(!best||h.t<best.t))best={...h,box:p.box}}return best}
function clearLine(a,b){const d=_v.copy(b).sub(a),l=d.length();return !rayWorld(a,d.divideScalar(l).clone(),l)}
// pushes a standing circle out of every box it overlaps; returns the boxes touched
function resolve(p,r,h,skipDoor){const hit=[];for(let it=0;it<3;it++){let any=false;for(const b of boxes){if(!b.on||b.y1<.06||b.y0>h||(skipDoor&&b.tag==='door'))continue;const dx=p.x-b.c.x,dz=p.z-b.c.z;if(dx*dx+dz*dz>(b.rad+r)**2)continue;
    const l=_a.set(p.x,b.c.y,p.z).applyMatrix4(b.i),cx=clamp(l.x,-b.h.x,b.h.x),cz=clamp(l.z,-b.h.z,b.h.z);let ox=l.x-cx,oz=l.z-cz,q=Math.hypot(ox,oz);if(q>=r)continue;
    if(q<1e-6){const ex=b.h.x-Math.abs(l.x),ez=b.h.z-Math.abs(l.z);if(ex<ez){l.x=Math.sign(l.x||1)*(b.h.x+r)}else l.z=Math.sign(l.z||1)*(b.h.z+r)}else{l.x=cx+ox/q*r;l.z=cz+oz/q*r}
    l.applyMatrix4(b.m);p.x=l.x;p.z=l.z;any=true;if(!hit.includes(b))hit.push(b)}if(!any)break}return hit}
// ---------------------------------------------------------------- navigation grid
const NC=.2,NX=68,NZ=168,OX=-6.8,OZ=-33;let nav;
const cell=(x,z)=>[clamp((x-OX)/NC|0,0,NX-1),clamp((z-OZ)/NC|0,0,NZ-1)];
function bakeNav(){nav=new Uint8Array(NX*NZ);const f=boxes.filter(b=>b.y1<.06&&b.y1>-.2);for(let j=0;j<NZ;j++)for(let i=0;i<NX;i++){const x=OX+(i+.5)*NC,z=OZ+(j+.5)*NC;const fl=f.some(b=>{const l=_a.set(x,b.c.y,z).applyMatrix4(b.i);return Math.abs(l.x)<=b.h.x&&Math.abs(l.z)<=b.h.z});const p=V(x,0,z);nav[j*NX+i]=fl&&!resolve(p,.33,1.8,true).length?1:0}}
function nearFree(i,j){if(nav[j*NX+i])return[i,j];for(let r=1;r<8;r++)for(let a=-r;a<=r;a++)for(let b=-r;b<=r;b++){if(Math.max(Math.abs(a),Math.abs(b))!==r)continue;const x=i+a,z=j+b;if(x>=0&&z>=0&&x<NX&&z<NZ&&nav[z*NX+x])return[x,z]}return null}
function gridClear(x0,z0,x1,z1){const n=Math.ceil(Math.hypot(x1-x0,z1-z0)/(NC*.5));for(let k=0;k<=n;k++){const[i,j]=cell(x0+(x1-x0)*k/n,z0+(z1-z0)*k/n);if(!nav[j*NX+i])return false}return true}
function path(from,to){const s=nearFree(...cell(from.x,from.z)),g=nearFree(...cell(to.x,to.z));if(!s||!g)return[];const G=new Float32Array(NX*NZ).fill(1e9),P=new Int32Array(NX*NZ).fill(-1),heap=[],si=s[1]*NX+s[0],gi=g[1]*NX+g[0];
  const push=(f,n)=>{let k=heap.push([f,n])-1;while(k){const p=(k-1)>>1;if(heap[p][0]<=heap[k][0])break;[heap[p],heap[k]]=[heap[k],heap[p]];k=p}},pop=()=>{const t=heap[0],l=heap.pop();if(heap.length){heap[0]=l;let k=0;for(;;){let c=2*k+1;if(c>=heap.length)break;if(c+1<heap.length&&heap[c+1][0]<heap[c][0])c++;if(heap[k][0]<=heap[c][0])break;[heap[k],heap[c]]=[heap[c],heap[k]];k=c}}return t};
  G[si]=0;push(0,si);while(heap.length){const[,n]=pop();if(n===gi)break;const x=n%NX,z=n/NX|0;for(let a=-1;a<2;a++)for(let b=-1;b<2;b++){if(!a&&!b)continue;const i=x+a,j=z+b;if(i<0||j<0||i>=NX||j>=NZ)continue;const m=j*NX+i;if(!nav[m]||(a&&b&&(!nav[z*NX+i]||!nav[j*NX+x])))continue;const c=G[n]+Math.hypot(a,b);if(c<G[m]-1e-4){G[m]=c;P[m]=n;push(c+Math.hypot(i-g[0],j-g[1]),m)}}}
  if(P[gi]<0&&gi!==si)return[];const o=[];for(let n=gi;n>=0;n=P[n])o.push(V(OX+(n%NX+.5)*NC,0,OZ+((n/NX|0)+.5)*NC));o.reverse();const w=[];let c={x:from.x,z:from.z},k=0;while(k<o.length-1){let q=o.length-1;while(q>k+1&&!gridClear(c.x,c.z,o[q].x,o[q].z))q--;w.push(o[q]);c=o[q];k=q}return w}
// ---------------------------------------------------------------- timers in game time (they stop while paused)
let tasks=[],time=0;const after=(s,f)=>tasks.push({t:time+s,f});
// ---------------------------------------------------------------- HUD
let msgId=0;function message(t,s){const id=++msgId;$('msg').textContent=t;if(s)after(s,()=>{if(id===msgId)$('msg').textContent=''})}
function hud(){$('hp').textContent='HEALTH  '+P.health;$('hp').style.color=P.health<=30?'#ff6a55':''}
function hurtFlash(){const e=$('dmg');e.style.transition='none';e.style.opacity=.5;e.offsetWidth;e.style.transition='opacity .5s';e.style.opacity=0}
// ---------------------------------------------------------------- player
const P={pos:V(),vel:V(),yaw:0,pitch:0,health:100,mag:MAG-1,chambered:true,spares:[MAG,MAG],loose:0,shown:[MAG-1,MAG],dead:false,crouch:false,eye:1.65,roll:0,canFire:true,busy:false,loading:false,step:0};
const keys={},stick={x:0,y:0};let clip='',clipEnd=0;
const spot=new T.SpotLight(new T.Color(1,.95,.85),45,24,27*Math.PI/180,.5,1.2);spot.position.set(.05,-.1,-.15);spot.castShadow=true;spot.shadow.mapSize.set(1024,1024);spot.shadow.bias=-.0015;spot.shadow.normalBias=.02;spot.shadow.camera.near=.3;cam.add(spot);cam.add(spot.target);spot.target.position.set(-.05,-.03,-5);
const flash=new T.PointLight(new T.Color(1,.75,.4),0,7,1.3);S.add(flash);
const SPILL=.12,vSpill=new T.PointLight(new T.Color(1,.93,.8),0,1.2,1.5);vSpill.position.set(.10,.06,-.02);VS.add(vSpill);let sprite,holes=[];
function playArms(n,blend,once){const a=arms.act[n];if(arms.cur&&arms.cur!==a&&blend){a.reset().play();arms.cur.crossFadeTo(a,blend,false)}else{arms.mix.stopAllAction();a.reset().play()}a.setLoop(once?T.LoopOnce:T.LoopRepeat);a.clampWhenFinished=true;arms.cur=a;clip=n;clipEnd=once?time+a.getClip().duration:0}
// The pistol follows scripts/player.gd: a chamber, separate magazines, loose rounds, and a striker that falls once each time the slide moves.
const run=g=>{const n=()=>{const r=g.next();if(!r.done)after(r.value,n)};n()},len=c=>arms.act[c].getClip().duration;let cueId=0;
function*whole(c,blend){playArms(c,blend,true);const id=++cueId;for(const[t,n]of CUES[c]||[])after(t,()=>{if(id===cueId&&!P.dead)sound(n,{d:-4})});yield len(c)}
const fullest=max=>{let b=-1;P.spares.forEach((n,i)=>{if(n<=max&&(b<0||n>P.spares[b]))b=i});return b};
function closeSlide(){P.locked=false;P.striker=true;if(P.mag>0){P.mag--;P.chambered=true}P.shown[0]=P.mag}
function*rack(){playArms('rack',.08,true);const id=++cueId;after(.53,()=>{if(id===cueId&&!P.dead)sound('reload_slide',{d:-4})});yield .53;if(P.dead)return;closeSlide();yield len('rack')-.53}
function reload(){if(P.loading)P.stop=true;if(P.dead||P.busy)return;run(function*(){
  if(!P.chambered&&P.mag>0){P.busy=true;yield*rack();P.busy=false;return}
  const b=fullest(MAG);if(b<0||(P.spares[b]<=P.mag&&!P.locked))return;P.busy=true;const fresh=P.spares.splice(b,1)[0];P.shown=[P.mag,fresh];
  if(P.locked){const c=empties++%2?'reload_slide_stop':'reload_speed';after(DROP[c],()=>{if(!P.dead)dropMag(P.mag)});yield*whole(c,.08);if(P.dead)return;P.mag=fresh;closeSlide()}
  else{yield*whole('reload_tactical',.08);if(P.dead)return;P.spares.push(P.mag);P.mag=fresh}
  P.shown[0]=P.mag;playArms('idle',0,false);if(!P.chambered&&P.mag>0)yield*rack();P.busy=false}())}
function checkMag(){if(P.loading)P.stop=true;if(P.dead||P.busy)return;run(function*(){P.busy=P.looking=true;P.shown[0]=P.mag;yield*whole('mag_check',.08);P.busy=P.looking=false}())}
function loadRounds(){if(P.loading)P.stop=true;if(P.dead||P.busy||P.loose<=0)return;let k=fullest(MAG-1),own=k<0;if(own&&P.mag>=MAG)return;run(function*(){
  P.busy=P.loading=true;P.stop=false;const show=()=>P.shown=[own?-1:P.mag,own?P.mag:P.spares[k]];if(own)sound('reload_mag_out',{d:-4});show();yield*whole('load_in',.08);
  while(!P.dead&&!P.stop&&P.loose>0){
    if(P.shown[1]===MAG){k=own?-1:fullest(MAG-1);if(own||(k<0&&P.mag>=MAG))break;own=k<0;playArms('load_next',0,true);yield .47;show();yield len('load_next')-.47;continue}
    yield*whole('load_round',0);if(P.dead)return;P.loose--;const n=++P.shown[1];if(own)P.mag=n;else P.spares[k]=n}
  if(P.dead)return;P.loading=false;playArms('load_out',0,true);yield len('load_out');if(P.dead)return;if(own)sound('reload_mag_in',{d:-4});P.shown[0]=P.mag;P.busy=false}())}
// ---- magazines on the floor
const DROP={reload_speed:.3,reload_slide_stop:.24},floorMags=[],onBone=new T.Matrix4().makeBasis(V(1,0,0),V(0,0,1),V(0,-1,0)).setPosition(0,.023055,.10653);
function dropMag(n){const o=lib['assets/player/pistol/duty_pistol/duty_pistol_magazine.glb'].scene.clone();o.traverse(x=>{const q=/^Round(\d)/.exec(x.name);if(q&&+q[1]>n)x.visible=false});cam.updateMatrixWorld();arms.mags[0].body.matrixWorld.clone().premultiply(cam.matrixWorld).multiply(onBone).decompose(o.position,o.quaternion,o.scale);o.scale.setScalar(1);S.add(o);P.shown[0]=-1;
  floorMags.push({obj:o,n,v:V(P.vel.x*.6,-.4,P.vel.z*.6),down:0,flat:new T.Quaternion().setFromEuler(new T.Euler(0,Math.random()*6.28,Math.PI/2,'YXZ')),prompt:()=>'Pick up magazine',use(){P.spares.push(this.n);sound('loose_rounds',{d:-4});floorMags.splice(floorMags.indexOf(this),1);o.removeFromParent()}})}
function updateMags(dt){for(const m of floorMags){const p=m.obj.position;if(!m.down){m.v.y-=9.8*dt;p.addScaledVector(m.v,dt);resolve(p,.05,.2);m.obj.rotateX(1.5*dt);if(p.y<.05){m.down=1e-3;sound('a_metal_03',{at:p.clone(),d:-6})}}else if(m.down<1){m.down=Math.min(1,m.down+dt*6);m.obj.quaternion.slerp(m.flat,m.down);p.y+=(.0145-p.y)*m.down}}}
// the rounds left in both magazines, and the slide held open: set after every animation step
function finishPose(){if(P.locked&&!DROP[clip])arms.slide.position.y=Math.min(arms.slide.position.y,arms.slideRest-SLIDE_LOCK);
  arms.mags.forEach((m,i)=>{const n=P.shown[i];m.body.scale.setScalar(n<0?1e-4:1);m.rounds.forEach((r,k)=>r.scale.setScalar(k<n?1:1e-4));m.follower.position.set(m.rest.x,m.rest.y-.002817*Math.max(n,0),m.rest.z-.009391*Math.max(n,0))})}
function fire(){if(P.loading)P.stop=true;if(!P.canFire||P.busy||P.dead)return;if(!P.chambered){playArms('dry',0,true);if(P.striker&&!P.locked){P.striker=false;sound('dry_fire',{d:-4})}return}P.canFire=false;if(P.mag>0)P.mag--;else{P.chambered=false;P.locked=true}P.shown[0]=P.mag;sound(pick(['m1911_shot_01','m1911_shot_02','m1911_shot_05']),{d:-4,rate:rnd(.96,1.04)});P.pitch=Math.min(1.45,P.pitch+.018);playArms('fire',0,true);
  sprite.visible=true;sprite.material.rotation=Math.random()*6.28;vFlash.intensity=.8;flash.intensity=9;after(.05,()=>{sprite.visible=false;vFlash.intensity=0;flash.intensity=0});
  const d=V(0,0,-1).applyQuaternion(cam.quaternion),o=cam.position,w=rayWorld(o,d,60);let best=w?w.t:60,g=null;for(const q of ghouls){if(q.state==='DEAD')continue;const t=q.ray(o,d);if(t!==null&&t<best){best=t;g=q}}
  const pt=o.clone().addScaledVector(d,best);if(g)g.hit(pt.y-g.pos.y>1.5?100:34,pt);else if(w&&w.box.tag!=='pickup')hole(pt,w);noise(P.pos,30);after(FIRE_DELAY,()=>P.canFire=true)}
function hole(pt,w){const m=new T.Mesh(holeGeo,holeMat);m.position.copy(pt).addScaledVector(w.n,.004);m.quaternion.setFromUnitVectors(V(0,0,1),w.n);m.rotateZ(Math.random()*6.28);(w.box.tag==='door'?door.obj:S).attach(m);holes.push(m);if(holes.length>30)holes.shift().removeFromParent()}
const holeGeo=new T.PlaneGeometry(.09,.09);let holeMat;
function light(){if(P.dead)return;spot.visible=!spot.visible;sound('flashlight_click_1',{d:-8})}
function damage(n){if(P.dead)return;P.health=Math.max(0,P.health-n);sound('owlish_gasp1',{d:-8});hurtFlash();hud();if(!P.health){P.dead=true;arms.root.visible=false;$('prompt').textContent='';message('YOU DIED\n'+(touch?'Tap RELOAD':'Press R')+' to restart',0)}}
function noise(at,r){for(const g of ghouls)g.hear(at,r)}
function target(){const d=V(0,0,-1).applyQuaternion(cam.quaternion),h=rayWorld(cam.position,d,REACH,true);if(h?.box.tag==='door')return door;if(h?.box.tag==='pickup')return h.box.ref;const at=cam.position.clone().addScaledVector(d,h?h.t:REACH);return floorMags.find(m=>m.obj.position.distanceTo(at)<.35)||null}
function interact(){if(P.dead)return;const t=target();if(t)t.use()}
function player(dt){let ix=(keys.KeyD||keys.ArrowRight?1:0)-(keys.KeyA||keys.ArrowLeft?1:0)+stick.x,iz=(keys.KeyS||keys.ArrowDown?1:0)-(keys.KeyW||keys.ArrowUp?1:0)+stick.y,l=Math.hypot(ix,iz);if(l>1){ix/=l;iz/=l}if(P.dead)ix=iz=0;const run=keys.ShiftLeft||keys.ShiftRight||Math.hypot(stick.x,stick.y)>.97;
  P.crouch=!!keys.KeyC&&!P.dead;if(P.loading&&run)P.stop=true;const sp=P.crouch?CROUCH:run&&!P.loading?SPRINT:WALK,s=Math.sin(P.yaw),c=Math.cos(P.yaw);P.vel.x=toward(P.vel.x,(ix*c+iz*s)*sp,ACC*sp*dt);P.vel.z=toward(P.vel.z,(-ix*s+iz*c)*sp,ACC*sp*dt);const ox=P.pos.x,oz=P.pos.z;P.pos.x+=P.vel.x*dt;P.pos.z+=P.vel.z*dt;
  if(!P.dead)for(const g of ghouls){if(g.state==='DEAD')continue;const dx=P.pos.x-g.pos.x,dz=P.pos.z-g.pos.z,q=Math.hypot(dx,dz)||1e-3;if(q<.67){P.pos.x=g.pos.x+dx/q*.67;P.pos.z=g.pos.z+dz/q*.67}}
  resolve(P.pos,.35,P.crouch?1.1:1.8);const mv=Math.hypot(P.pos.x-ox,P.pos.z-oz);P.speed=mv/dt;P.step+=mv;if(P.step>1.7){P.step=0;sound('owlish_hard_footstep'+(1+(Math.random()*4|0)),{d:P.crouch?-22:-12,rate:rnd(.92,1.08)});if(run&&!P.crouch&&!P.loading)noise(P.pos,9)}
  const eye=P.dead?.25:P.crouch?.95:1.65;P.eye+=(eye-P.eye)*Math.min(1,dt*(P.dead?5:10));P.roll+=((P.dead?1.2:0)-P.roll)*Math.min(1,dt*5);
  cam.position.set(P.pos.x,P.eye,P.pos.z);cam.rotation.set(P.pitch,P.yaw,P.roll);cam.updateMatrixWorld(true);
  if(!P.busy&&time>=clipEnd){const n=P.speed>WALK+.5?'sprint':P.speed>.4?'walk':'idle';if(clip!==n)playArms(n,.18,false)}
  const t=P.dead?null:target();$('prompt').textContent=t?(touch?'':'[E] ')+t.prompt():''}
// ---------------------------------------------------------------- door
class Door{constructor(o,m){this.obj=o;this.box=new Box(m,[.98,2.16,.12],'door');boxes.push(this.box);this.off=new T.Matrix4().makeTranslation(.49,1.08,0);this.reset()}
  reset(){this.open=false;this.hits=0;this.an=null;this.obj.rotation.y=0;this.box.on=true;this.sync()}
  sync(){this.obj.updateMatrixWorld(true);const o=this.obj;this.box.set(new T.Matrix4().compose(o.position,o.quaternion,V(1,1,1)).multiply(this.off))}
  prompt(){return this.open?'Close door':'Open door'}away(p){return(p.z-this.obj.position.z>0?1:-1)*100*Math.PI/180}
  at(){return this.obj.position.clone().add(V(.5,1.1,0))}
  use(){if(this.an)return;sound(this.open?'a_door_close_01':'a_door_open',{at:this.at()});this.swing(this.open?0:this.away(P.pos),1.1)}
  bang(g){if(this.open||this.an)return;if(++this.hits>=4){this.hits=0;sound('a_slam_01',{at:this.at(),d:3});this.swing(this.away(g.pos),.25)}else sound('a_slam_01',{at:this.at()})}
  swing(a,s){this.open=a!==0;this.box.on=false;this.an={from:this.obj.rotation.y,to:a,t:0,s}}
  update(dt){const a=this.an;if(!a)return;a.t=Math.min(1,a.t+dt/a.s);this.obj.rotation.y=a.from+(a.to-a.from)*(.5-.5*Math.cos(Math.PI*a.t));if(a.t>=1){this.an=null;this.sync();this.box.on=true}}}
class Pickup{constructor(o,b,kind,amount){this.obj=o;this.kind=kind;this.amount=amount;this.box=b;b.tag='pickup';b.ref=this}reset(){this.gone=false;this.obj.visible=true}
  prompt(){return this.kind?(P.health>=100?'Medical kit (health is full)':'Use medical kit'):'Take loose pistol rounds'}
  use(){if(this.kind){if(P.health>=100)return;P.health=Math.min(100,P.health+this.amount)}else{P.loose+=this.amount;sound('loose_rounds',{d:-4});if(!P.hint){P.hint=true;message('Loose rounds. '+(touch?'Tap LOAD':'Press T')+' to load them into your magazines',5)}}hud();this.gone=true;this.obj.visible=false}}
// ---------------------------------------------------------------- ghoul
const GROWL=['zombie_1','zombie_3','zombie_5','zombie_8'];
class Ghoul{constructor(o,g){this.obj=o;this.home=o.position.clone();this.homeYaw=new T.Euler().setFromQuaternion(o.quaternion,'YXZ').y;this.mix=new T.AnimationMixer(g.scene);this.act={};for(const c of g.animations)this.act[c.name]=this.mix.clipAction(c);this.pos=o.position;this.vel=V();this.goal=V();this.reset()}
  reset(){this.token={};this.pos.copy(this.home);this.yaw=this.homeYaw;this.vel.set(0,0,0);this.goal.copy(this.home);this.state='IDLE';this.health=100;this.sees=false;this.unseen=0;this.growl=3;this.bang=0;this.stag=0;this.way=[];this.repath=0;this.cur='';this.mix.stopAllAction();this.act.idle.reset().play();this.cur='idle';this.last=this.act.idle}
  play(n,sp=1){const loop=n==='idle'||n==='walk'||n==='run';if(loop&&(this.cur===n||this.bang>.3))return;const a=this.act[n];if(!a)return;const l=this.last;a.reset();a.timeScale=sp;a.setLoop(loop?T.LoopRepeat:T.LoopOnce);a.clampWhenFinished=true;a.play();if(l&&l!==a)l.crossFadeTo(a,.15,false);this.last=a;this.cur=n}
  say(n){sound(n,{at:this.pos.clone().setY(1.6),rate:rnd(.85,1),d:2})}
  ray(o,d){const x=o.x-this.pos.x,z=o.z-this.pos.z,a=d.x*d.x+d.z*d.z,b=x*d.x+z*d.z,c=x*x+z*z-.32*.32,q=b*b-a*c;if(a<1e-8||q<0)return null;const t=(-b-Math.sqrt(q))/a,y=o.y+d.y*t;return t>0&&y>0&&y<1.85?t:null}
  hear(at,r){if(this.state==='DEAD'||this.pos.distanceTo(at)>r)return;this.goal.copy(at);this.unseen=0;if(this.state==='IDLE')this.chase()}
  chase(){this.state='CHASE';this.say('zombie_12')}
  hit(n,pt){puff(pt);this.health-=n;if(this.health<=0){this.state='DEAD';this.say(GROWL[0]);this.play(pick(['dead1','dead2','dead3']));if(ghouls.every(g=>g.state==='DEAD'))after(2.5,()=>{if(!P.dead)message('AREA CLEAR\nBoth ghouls are down. '+(touch?'Use Menu to play again.':'Press Esc to play again.'),8)});return}
    this.goal.copy(P.pos);this.unseen=0;if(this.stag<=0){this.stag=1.5;this.state='STAGGER';this.vel.set(0,0,0);this.play('hurt',1.8);const k=this.token;after(.7,()=>{if(k===this.token&&this.state==='STAGGER')this.state='CHASE'})}else if(this.state==='IDLE')this.chase()}
  see(){if(P.dead||this.pos.distanceTo(P.pos)>16)return false;const e=this.pos.clone().setY(1.6),c=P.pos.clone().setY(P.crouch?.6:.9);if(this.state==='IDLE'){const d=c.clone().sub(e).normalize();if(Math.sin(this.yaw)*d.x+Math.cos(this.yaw)*d.z<.1)return false}return clearLine(e,c)}
  attack(){this.state='ATTACK';this.play(pick(['attack1_l','attack1_r','attack2']),1.5);this.say(pick(GROWL));const k=this.token;after(.5,()=>{if(k!==this.token||this.state!=='ATTACK')return;const dx=P.pos.x-this.pos.x,dz=P.pos.z-this.pos.z,l=Math.hypot(dx,dz)||1;if(l<2&&(Math.sin(this.yaw)*dx+Math.cos(this.yaw)*dz)/l>.3)damage(20);after(.6,()=>{if(k===this.token&&this.state==='ATTACK')this.state='CHASE'})})}
  update(dt){if(this.state==='DEAD')return;this.bang-=dt;this.stag-=dt;this.sees=this.see();if(this.sees){this.unseen=0;this.goal.copy(P.pos);if(this.state==='IDLE')this.chase()}else if(this.state==='CHASE'&&(this.unseen+=dt)>6){this.state='IDLE';this.play('idle')}
    let tx=0,tz=0,acc=14;if(this.state==='CHASE'){if(this.sees&&this.pos.distanceTo(P.pos)<1.7){this.attack()}else{acc=10;if((this.repath-=dt)<=0){this.repath=.3;this.way=path(this.pos,this.goal)}while(this.way.length&&Math.hypot(this.way[0].x-this.pos.x,this.way[0].z-this.pos.z)<.25)this.way.shift();const n=this.way[0]||this.goal,hx=n.x-this.pos.x,hz=n.z-this.pos.z,l=Math.hypot(hx,hz);
        if(l<.25){this.vel.set(0,0,0);this.play('idle')}else{const sp=this.sees?3.6:1.76;tx=hx/l*sp;tz=hz/l*sp;let a=Math.atan2(hx,hz)-this.yaw;a=Math.atan2(Math.sin(a),Math.cos(a));this.yaw+=a*Math.min(1,dt*8);this.play(this.sees?'run':'walk')}}}
    this.vel.x=toward(this.vel.x,tx,acc*dt);this.vel.z=toward(this.vel.z,tz,acc*dt);this.pos.x+=this.vel.x*dt;this.pos.z+=this.vel.z*dt;
    for(const g of ghouls){if(g===this||g.state==='DEAD')continue;const dx=this.pos.x-g.pos.x,dz=this.pos.z-g.pos.z,q=Math.hypot(dx,dz)||1e-3;if(q<.64){this.pos.x+=dx/q*(.64-q);this.pos.z+=dz/q*(.64-q)}}
    {const dx=this.pos.x-P.pos.x,dz=this.pos.z-P.pos.z,q=Math.hypot(dx,dz)||1e-3;if(q<.67&&!P.dead){this.pos.x+=dx/q*(.67-q);this.pos.z+=dz/q*(.67-q)}}
    const hit=resolve(this.pos,.32,1.8);if(this.bang<=0&&this.state==='CHASE'&&hit.some(b=>b.tag==='door')&&!door.open){this.play('attack2',1.5);this.bang=1.3;this.unseen=0;door.bang(this)}
    if((this.growl-=dt)<=0){this.growl=rnd(4,9);this.say(pick(GROWL))}this.obj.rotation.set(0,this.yaw,0)}}
const puffs=[];let puffMat;function puff(p){for(let i=0;i<3;i++){const s=new T.Sprite(puffMat.clone());s.position.copy(p);s.scale.setScalar(.08);s.userData={t:0,v:V(rnd(-.6,.6),rnd(0,.7),rnd(-.6,.6))};S.add(s);puffs.push(s)}}
// ---------------------------------------------------------------- build
async function build(){const names=Object.keys(D.map);let n=0;const GL=new GLTFLoader(),TL=new T.TextureLoader();
  for(const f of names){const k=D.map[f];if(k.endsWith('.glb')){lib[f]=await GL.parseAsync(bytes(k).buffer,'')}else{const u=URL.createObjectURL(new Blob([bytes(k)],{type:'image/webp'}));const t=texs[f]=await TL.loadAsync(u);t.colorSpace=/_(normal|orm)\.png$/.test(f)?T.NoColorSpace:T.SRGBColorSpace;t.anisotropy=4;URL.revokeObjectURL(u)}$('load').textContent='Loading '+Math.round(++n/names.length*100)+'%'}
  const M=t=>new T.Matrix4().set(t[0],t[1],t[2],t[9],t[3],t[4],t[5],t[10],t[6],t[7],t[8],t[11],0,0,0,1);
  const add=(f,o,c)=>{const g=lib[f],m=c?clone(g.scene):g.scene.clone();o.add(m);m.traverse(x=>{if(x.isMesh){x.castShadow=!/corridor_kit\/(floor|ceiling|lamp)/.test(f);x.receiveShadow=true;if(x.isSkinnedMesh)x.frustumCulled=false;for(const t of['map','normalMap'])if(x.material[t])x.material[t].anisotropy=4}});return{scene:m,animations:g.animations}};
  const box=(k,w)=>new Box(k.transform?w.clone().multiply(M(k.transform)):w,k.shape.size);
  (function go(n,par,w){if(n.name==='Player'){start.set(n.transform[9],0,n.transform[11]);return}const m=n.transform?w.clone().multiply(M(n.transform)):w,o=new T.Object3D();o.name=n.name;m.decompose(o.position,o.quaternion,o.scale);let special=false;const kid=t=>n.kids.find(k=>k.name===t);
    if(n.script==='scripts/door.gd'){special=true;S.add(o);add(kid('Model').mesh,o);door=new Door(o,m)}
    else if(n.script==='scripts/pickup.gd'){special=true;S.add(o);add(kid('Model').mesh,o);pickups.push(new Pickup(o,box(kid('Collision'),m),+n.kind,+n.amount))}
    else if(n.script==='scripts/ghoul.gd'){special=true;S.add(o);ghouls.push(new Ghoul(o,add(kid('Model').mesh,o,true)))}
    else if(n.mesh){S.add(o);add(n.mesh,o)}
    else if(n.type==='OmniLight3D'){const e=+n.light_energy*6,l=new T.PointLight(new T.Color(...n.light_color.slice(0,3)),e,+n.omni_range,1.3);l.position.copy(o.position);S.add(l);lamps.push({l,e,fl:!!n.script,t:rnd(.6,4),n:0})}
    else if(n.type==='Decal'){const c=n.modulate||[1,1,1],q=new T.Mesh(new T.PlaneGeometry(n.size[0],n.size[2]).rotateX(-Math.PI/2),new T.MeshStandardMaterial({map:texs[n.texture_albedo],color:new T.Color(...c.slice(0,3)),normalMap:texs[n.texture_normal],roughnessMap:texs[n.texture_orm],roughness:1,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2}));q.position.y=.012;q.receiveShadow=true;o.add(q);S.add(o)}
    else if(n.type==='CollisionShape3D'&&n.shape.size)boxes.push(new Box(m,n.shape.size));
    if(!special)for(const k of n.kids)go(k,o,m)})(D.scene,S,new T.Matrix4());
  const g=lib['assets/player/arms/fps_hands.glb'];arms={root:g.scene,mix:new T.AnimationMixer(g.scene),act:{}};VS.add(g.scene);g.scene.traverse(x=>x.frustumCulled=false);for(const c of g.animations)arms.act[c.name]=arms.mix.clipAction(c);arms.muzzle=g.scene.getObjectByName('muzzle');arms.slide=g.scene.getObjectByName('slide');arms.slideRest=arms.slide.position.y;arms.mags=['',2].map(k=>{const q=k?'_2':'',f=g.scene.getObjectByName('follower'+q);return{body:g.scene.getObjectByName('magazine'+k),rounds:Array.from({length:MAG},(_,i)=>g.scene.getObjectByName('round'+(i+1)+q)),follower:f,rest:f.position.clone()}});
  const mt=texs['assets/vfx/particles/muzzle_01.png'];sprite=new T.Sprite(new T.SpriteMaterial({map:mt,color:new T.Color(1,.8,.5),blending:T.AdditiveBlending,depthWrite:false,transparent:true}));sprite.scale.setScalar(.2);sprite.visible=false;VS.add(sprite);
  {const b='assets/decals/bullet/bullet_hole';holeMat=new T.MeshStandardMaterial({map:texs[b+'.png'],normalMap:texs[b+'_normal.png'],roughnessMap:texs[b+'_orm.png'],roughness:1,transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-3})};
  const cv=document.createElement('canvas');cv.width=cv.height=64;const x=cv.getContext('2d'),gr=x.createRadialGradient(32,32,2,32,32,30);gr.addColorStop(0,'rgba(90,6,4,1)');gr.addColorStop(1,'rgba(60,2,2,0)');x.fillStyle=gr;x.fillRect(0,0,64,64);puffMat=new T.SpriteMaterial({map:new T.CanvasTexture(cv),transparent:true,depthWrite:false});
  const on=spot.visible;spot.visible=false;S.environment=pm.fromScene(S,0,.1,40,{position:new T.Vector3(0,1.5,-7)}).texture;spot.visible=on;S.environmentIntensity=.8;      // what metal and wet surfaces reflect: the corridor itself
  door.sync();bakeNav();reset()}
function reset(){tasks=[];P.pos.copy(start);P.vel.set(0,0,0);Object.assign(P,{yaw:0,pitch:0,health:100,mag:MAG-1,chambered:true,striker:true,spares:[MAG,MAG],loose:0,shown:[MAG-1,MAG],hint:false,tilt:0,dead:false,eye:1.65,roll:0,canFire:true,busy:false,loading:false,looking:false,stop:false,locked:false,step:0,speed:0});spot.visible=true;arms.root.visible=true;sprite.visible=false;vFlash.intensity=flash.intensity=0;door.reset();for(const g of ghouls)g.reset();for(const p of pickups)p.reset();for(const h of holes)h.removeFromParent();holes=[];for(const m of floorMags)m.obj.removeFromParent();floorMags.length=0;cueId++;arms.cur=null;playArms('draw',0,true);hud();
  message(touch?'Left side: move (push far to sprint)   Right side: look':'WASD move   Shift sprint   C crouch   F flashlight\nLeft mouse fire   R reload   Q look at magazine   T load loose rounds\nE interact   Esc menu',12)}
// ---------------------------------------------------------------- loop
let bright=.5;const _m=V();
function step(dt){time+=dt;for(const t of tasks.filter(t=>t.t<=time)){const i=tasks.indexOf(t);if(i<0)continue;tasks.splice(i,1);t.f()}player(dt);door.update(dt);updateMags(dt);for(const g of ghouls){g.update(dt);g.mix.update(dt)}
  for(const q of lamps){if(!q.fl)continue;if((q.t-=dt)>0)continue;if(q.n<=0)q.n=(2+(Math.random()*4|0))*2;q.n--;q.l.intensity=q.n%2?q.e*rnd(0,.25):q.e;q.t=q.n>0?rnd(.03,.12):rnd(.6,4)}
  for(let i=puffs.length;i--;){const s=puffs[i],u=s.userData;u.t+=dt;s.position.addScaledVector(u.v,dt);u.v.y-=2*dt;s.scale.setScalar(.08+u.t*.5);s.material.opacity=1-u.t/.4;if(u.t>.4){s.removeFromParent();s.material.dispose();puffs.splice(i,1)}}
  arms.mix.update(dt);finishPose();P.tilt+=((P.loading?1:0)-P.tilt)*Math.min(1,dt*7);spot.target.position.y=-.03-2.7*P.tilt;vSpill.intensity+=((P.looking&&spot.visible?SPILL:0)-vSpill.intensity)*Math.min(1,dt*8);arms.root.updateMatrixWorld(true);arms.muzzle.getWorldPosition(_m);sprite.position.copy(_m);vFlash.position.copy(_m);flash.position.copy(_m).applyMatrix4(cam.matrixWorld);
  let b=.12;const col=_a.set(.1,.11,.12);for(const q of lamps){const d=q.l.position.distanceTo(cam.position);if(d<q.l.distance){const k=q.l.intensity/6*(1-(d/q.l.distance)**2);b+=k;col.x+=q.l.color.r*k;col.y+=q.l.color.g*k;col.z+=q.l.color.b*k}}bright+=(b-bright)*Math.min(1,dt*18);const mx=Math.max(col.x,col.y,col.z);vKey.color.setRGB(col.x/mx,col.y/mx,col.z/mx);vKey.intensity=bright*.9;vHemi.intensity=.06+bright*.25;VS.environmentIntensity=.04+bright*.16}
function draw(){R.clear();R.render(S,cam);R.clearDepth();R.render(VS,vcam);listener()}
let state='menu',last=0,slow=0,fc=0,ft=0;
function frame(t){requestAnimationFrame(frame);const dt=Math.min(.05,(t-last)/1000||.016),raw=t-last;last=t;if(state!=='play')return;let r=dt;while(r>1e-4){const h=Math.min(r,1/60);step(h);r-=h}draw();
  fc++;ft+=raw;if(ft>1500){const fps=fc*1000/ft;fc=ft=0;if(fps<38&&scale>.55){scale*=.82;resize();if(scale<.8&&spot.castShadow&&++slow>1){spot.castShadow=false}}}}
// ---------------------------------------------------------------- input
const canvas=R.domElement;let locked=false,free=false;
function lock(){if(touch)return;try{const p=canvas.requestPointerLock?.();if(!canvas.requestPointerLock)noLock();p?.catch?.(noLock)}catch(e){noLock()}}
function noLock(){if(locked||state!=='play'||free)return;free=true;message('Mouse capture is blocked here, so hold the right mouse button to look.\nFor normal mouse aim, open the downloaded file in Chrome, Edge or Firefox.',10)}
async function begin(){state='play';$('menu').hidden=true;document.body.classList.add('on');for(const k in keys)keys[k]=false;initAudio();lock();last=performance.now()}
function pause(){if(state!=='play')return;state='pause';$('menu').hidden=false;$('start').textContent='Resume';$('again').hidden=false;document.body.classList.remove('on');stick.x=stick.y=0}
$('start').onclick=begin;$('again').onclick=()=>{reset();begin()};
document.addEventListener('pointerlockchange',()=>{const was=locked;locked=document.pointerLockElement===canvas;if(locked)free=false;if(was&&!locked)pause()});document.addEventListener('pointerlockerror',noLock);
addEventListener('blur',pause);document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
document.addEventListener('mousemove',e=>{if(state!=='play'||P.dead||!(locked||(free&&e.buttons&2)))return;look(e.movementX,e.movementY,sens)});
function look(x,y,s){P.yaw-=x*s;P.pitch=clamp(P.pitch-y*s,-1.45,1.45)}
canvas.addEventListener('mousedown',e=>{if(state==='play'&&e.button===0&&!touch)fire()});document.addEventListener('contextmenu',e=>e.preventDefault());
const press=c=>{if(c==='KeyR')P.dead?reset():reload();if(c==='KeyQ')checkMag();if(c==='KeyT')loadRounds();if(c==='KeyF')light();if(c==='KeyE')interact()};
addEventListener('keydown',e=>{if(state!=='play')return;if(e.code==='Escape'){if(document.exitPointerLock&&locked)document.exitPointerLock();else pause();return}if(/^(Arrow|Space|Tab)/.test(e.code))e.preventDefault();if(e.ctrlKey||e.metaKey)return;if(!e.repeat)press(e.code);keys[e.code]=true});addEventListener('keyup',e=>{keys[e.code]=false});
$('sens').oninput=e=>sens=.0022*e.target.value;$('vol').oninput=e=>{vol=+e.target.value;if(master)master.gain.value=vol};
if(touch){document.body.classList.add('touch');let mv=null,lk=null;const pad=$('pad'),nub=$('nub');
  canvas.addEventListener('touchstart',e=>{e.preventDefault();for(const t of e.changedTouches){if(t.clientX<innerWidth*.45&&!mv){mv={id:t.identifier,x:t.clientX,y:t.clientY};pad.style.cssText=`display:block;left:${t.clientX-55}px;top:${t.clientY-55}px`}else if(!lk)lk={id:t.identifier,x:t.clientX,y:t.clientY}}},{passive:false});
  canvas.addEventListener('touchmove',e=>{e.preventDefault();for(const t of e.changedTouches){if(mv?.id===t.identifier){let x=(t.clientX-mv.x)/55,y=(t.clientY-mv.y)/55;const l=Math.hypot(x,y);if(l>1){x/=l;y/=l}stick.x=x;stick.y=y;nub.style.transform=`translate(${x*35}px,${y*35}px)`}if(lk?.id===t.identifier&&state==='play'&&!P.dead){look(t.clientX-lk.x,t.clientY-lk.y,sens*2.4);lk.x=t.clientX;lk.y=t.clientY}}},{passive:false});
  const end=e=>{for(const t of e.changedTouches){if(mv?.id===t.identifier){mv=null;stick.x=stick.y=0;pad.style.display='none'}if(lk?.id===t.identifier)lk=null}};canvas.addEventListener('touchend',end);canvas.addEventListener('touchcancel',end);
  const B=(id,f)=>$(id).addEventListener('touchstart',e=>{e.preventDefault();if(state==='play')f()},{passive:false});B('bFire',fire);B('bRel',()=>press('KeyR'));B('bChk',checkMag);B('bLoad',loadRounds);B('bLit',light);B('bUse',interact);B('bCr',()=>{keys.KeyC=!keys.KeyC;$('bCr').classList.toggle('sel',keys.KeyC)});B('bMenu',pause)}
window.BS13={P,floorMags,checkMag,loadRounds,reload,arms:()=>arms,interact,target,keys,step,draw,reset,press,fire,get door(){return door},get ghouls(){return ghouls},get pickups(){return pickups},boxes,path,cam,setState:s=>state=s,lamps,info:()=>R.info.render};
build().then(()=>{step(.6);draw();$('load').textContent='';$('start').hidden=false;window.READY=true;requestAnimationFrame(frame)}).catch(e=>{$('load').textContent='Could not start: '+e.message;console.error(e)});
