import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

async function getModel() {
  const get = async path => {
    const response=await fetch(path);
    if (!response.ok) throw Error('GLB '+response.status);
    return response.arrayBuffer();
  };
  if (typeof DecompressionStream !== 'undefined') {
    try {
      const payload=await get(__MODEL_PATH__+'.gz');
      const magic=new Uint8Array(payload,0,4);
      if (magic[0]===0x67 && magic[1]===0x6c) return payload;
      const stream=new Blob([payload]).stream().pipeThrough(new DecompressionStream('gzip'));
      return await new Response(stream).arrayBuffer();
    } catch { /* Uncompressed fallback for proxies that mishandle gzip. */ }
  }
  return get(__MODEL_PATH__);
}

const poses={
  full: [21, 3, 1, 0,5.13,0],
  head: [-14,3,4.8,0,8.16,.12],
  hand: [12,1,2.82,2.84,4.33,.25],
  mount: [-153,-8,3.1,0,5.75,-1.27]
};
export async function show(stage,fail) {
  const canvas=document.createElement('canvas');
  const gl=canvas.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true});
  if(!gl) throw Error('WebGL unavailable');
  const payload=getModel();
  const renderer=new THREE.WebGLRenderer({canvas,context:gl,alpha:true,antialias:true});
  canvas.tabIndex=0;
  canvas.setAttribute('aria-label','猛虎王人形模型，方向键可旋转，Home 复位');
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
  renderer.toneMapping=THREE.LinearToneMapping;
  renderer.toneMappingExposure=.84;
  const scene=new THREE.Scene();
  const pmrem=new THREE.PMREMGenerator(renderer);
  const room=new RoomEnvironment();
  scene.environment=pmrem.fromScene(room,.015).texture;
  scene.environmentIntensity=.51;
  room.dispose();pmrem.dispose();
  for(const [color,power,pos] of [
    [0xfff3e4,2.14,[-5,7,5]],[0xf6f2ff,.6,[5,1,4]],
    [0xadbfff,2.45,[4,4,-5]],[0xffe6cf,1.78,[-3,2,-4]]
  ]){
    const light=new THREE.DirectionalLight(color,power);
    light.position.set(...pos);
    scene.add(light);
  }
  const model=await new GLTFLoader().parseAsync(await payload,'');
  scene.add(model.scene);
  const camera=new THREE.OrthographicCamera(-1,1,1,-1,.1,100);
  const orbit=new OrbitControls(camera,canvas);
  orbit.enablePan=false;
  orbit.minZoom=.74;
  orbit.maxZoom=8;
  orbit.minPolarAngle=.1;
  orbit.maxPolarAngle=Math.PI-.1;
  orbit.rotateSpeed=.75;
  const rad=THREE.MathUtils.degToRad;
  let pending=false;
  function draw(){
    if(pending)return;
    pending=true;
    requestAnimationFrame(()=>{
      pending=false;
      if (!stage.clientWidth) return;
      // The decorative ellipse is aligned to the standing view, never to a floating close-up.
      const angled = Math.abs(orbit.getPolarAngle()-Math.PI/2) > rad(11);
      stage.toggleAttribute('data-free', angled || Math.abs(camera.zoom-1) > .02);
      stage.toggleAttribute('data-cropped', camera.zoom > 1.04);
      renderer.render(scene,camera);
    });
  }
  function resize(){
    const w=stage.clientWidth,h=stage.clientHeight;
    if(!w||!h)return;
    renderer.setSize(w,h,false);
    const scale=Math.max(10.95/h,8.5/w)/2;
    camera.top=h*scale;
    camera.bottom=-camera.top;
    camera.right=w*scale;
    camera.left=-camera.right;
    camera.updateProjectionMatrix();
    draw();
  }
  function face(azimuth,polar){
    camera.position.setFromSphericalCoords(30,polar,azimuth).add(orbit.target);
    orbit.update();
    camera.updateProjectionMatrix();
    draw();
  }
  function apply(key) {
    if(key==='reset') key='full';
    if(poses[key]){
      const [az,el,zoom,...target]=poses[key];
      orbit.target.fromArray(target);
      camera.zoom=zoom;
      face(rad(az),rad(90-el));
      stage.dataset.focus=key;
      document.querySelectorAll('.views button').forEach(b=>b.setAttribute('aria-pressed',String(key===b.dataset.action)));
    }else if(key==='in'||key==='out'){
      camera.zoom=THREE.MathUtils.clamp(camera.zoom*(key==='in'?1.2:1/1.2),orbit.minZoom,orbit.maxZoom);
      camera.updateProjectionMatrix();draw();
    }else{
      const az=orbit.getAzimuthalAngle()+rad(({prev:-30,next:30})[key]||0);
      const polar=orbit.getPolarAngle()+rad(({up:-12,down:12})[key]||0);
      face(az,THREE.MathUtils.clamp(polar,orbit.minPolarAngle,orbit.maxPolarAngle));
    }
  }
  canvas.onkeydown=e=>{
    const key=({ArrowLeft:'prev',ArrowRight:'next',ArrowUp:'up',ArrowDown:'down','+':'in','=':'in','-':'out',Home:'reset'})[e.key];
    if (key) { e.preventDefault();apply(key); }
  };
  canvas.addEventListener('webglcontextlost',fail,{once:true});
  stage.append(canvas);
  orbit.addEventListener('change',draw);
  new ResizeObserver(resize).observe(stage);
  resize();apply('full');
  // Draw only on interaction or resize. The model contains no animation clips.
  await new Promise(done=>requestAnimationFrame(done));
  return apply;
}
