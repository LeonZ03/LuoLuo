import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const $ = id => document.getElementById(id);
const stage = $('stage');
const status = $('status');
const overlay = $('overlay');
const opacity = $('opacity');

async function display({angles, center, span}, {
  label, crop, pixelsPerUnit, width = span, maxZoom = 3.5, details = {}, pan = false,
  feet = [], cage
}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.LinearToneMapping;
  renderer.toneMappingExposure = .86;
  renderer.domElement.setAttribute('aria-label', label);
  stage.prepend(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-2,2,2,-2,.05,100);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enablePan = pan;
  controls.minZoom = .6;
  controls.maxZoom = maxZoom;
  controls.target.fromArray(center);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  scene.environment = pmrem.fromScene(room, .025).texture;
  scene.environmentIntensity = .67;
  room.dispose();
  pmrem.dispose();
  for (const [color, power, pos] of [
    [0xfff4ed,2.15,[-4,6,6]], [0xecf8ff,.62,[5,1,3]], [0xfff5ed,1.8,[2,4,-4]]
  ]) {
    const light = new THREE.DirectionalLight(color, power);
    light.position.set(...pos);
    scene.add(light);
  }

  // An embedded, losslessly compressed copy also works from file:// in Edge.
  const bytes = atob('H6_BINARY_PAYLOAD');
  const packed = new Uint8Array(bytes.length);
  for (let i=0; i<bytes.length; i++) packed[i] = bytes.charCodeAt(i);
  const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'));
  const glb = await new Response(stream).arrayBuffer();
  const { scene: model } = await new GLTFLoader().parseAsync(glb, '');
  scene.add(model);
  // Soft contact under each sole, kept separate from the model and hidden
  // from below by the one-sided ground planes.
  const ground = new THREE.Group();
  scene.add(ground);
  if (feet.length) {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 128;
    const ctx = canvas.getContext('2d');
    const shade = ctx.createRadialGradient(64,64,0,64,64,64);
    shade.addColorStop(0,'rgba(0,0,0,.42)');
    shade.addColorStop(.43,'rgba(0,0,0,.27)');
    shade.addColorStop(1,'rgba(0,0,0,0)');
    ctx.fillStyle = shade;
    ctx.fillRect(0,0,128,128);
    const material = new THREE.MeshBasicMaterial({
      map: new THREE.CanvasTexture(canvas), transparent: true, depthWrite: false
    });
    const plane = new THREE.PlaneGeometry(3.6,4.1);
    for (const [x,z] of feet) {
      const contact = new THREE.Mesh(plane,material);
      contact.rotation.x = -Math.PI/2;
      contact.position.set(x,-.004,z);
      ground.add(contact);
    }
  }
  const clay = new THREE.MeshStandardMaterial({color:0xc1c8cc, roughness:.7});
  const wire = new THREE.MeshBasicMaterial({color:0x173f4a, wireframe:true});
  const painted = new Map();
  model.traverse(o => { if(o.isMesh) painted.set(o, o.material); });

  // In shoulder mode draw the source quads, without glTF's triangle diagonals.
  const shoulder = new Set();
  const controlNet = new THREE.Group();
  if (cage) {
    model.getObjectByName(cage.name).traverse(obj => { if(obj.isMesh) shoulder.add(obj); });
    const positions = new THREE.Float32BufferAttribute(cage.positions,3);
    const skin = new THREE.BufferGeometry(), lines = new THREE.BufferGeometry();
    skin.setAttribute('position',positions);
    lines.setAttribute('position',positions);
    skin.setIndex(cage.quads.flatMap(([a,b,c,d]) => [a,b,c,a,c,d]));
    lines.setIndex(cage.quads.flatMap(([a,b,c,d]) => [a,b,b,c,c,d,d,a]));
    skin.computeVertexNormals();
    controlNet.add(new THREE.Mesh(skin, new THREE.MeshStandardMaterial({
      color:0x42b2ae, roughness:.62, polygonOffset:true, polygonOffsetFactor:2,
      polygonOffsetUnits:2, side:THREE.DoubleSide
    })));
    controlNet.add(new THREE.LineSegments(lines,new THREE.LineBasicMaterial({color:0x082b37})));
    scene.add(controlNet);
  }
  let mode = 'paint';
  function updateSurface() {
    const isolated = stage.dataset.focus==='shoulder';
    const showNet = isolated && mode==='wire';
    ground.visible = !isolated;
    controlNet.visible = showNet;
    model.visible = !showNet;
    for (const [obj,original] of painted) {
      obj.visible = !isolated || shoulder.has(obj);
      obj.material = mode==='clay' ? clay : mode==='wire' ? wire : original;
    }
    document.querySelector('[data-mode=wire]').textContent = isolated ? '布线' : '线框';
    stage.dataset.surface = showNet ? 'quads' : mode;
  }

  let scheduled = false;
  function draw() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => {
      scheduled = false;
      const scale = stage.clientHeight * camera.zoom / (camera.top-camera.bottom) / pixelsPerUnit;
      overlay.style.width = overlay.width * scale + 'px';
      overlay.style.height = overlay.height * scale + 'px';
      renderer.render(scene, camera);
    });
  }
  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w,h,false);
    const unit = Math.max(span/h, width/w) / 2;
    camera.top = h*unit;
    camera.bottom = -camera.top;
    camera.right = w*unit;
    camera.left = -camera.right;
    camera.updateProjectionMatrix();
    draw();
  }
  const ref = new Image();
  const {width: ow, height: oh} = overlay;
  ref.onload = () => overlay.getContext('2d').drawImage(ref,...crop,ow,oh,0,0,ow,oh);
  ref.src = './concept.png';
  function compare(on) {
    opacity.hidden = overlay.hidden = !on;
    overlay.style.opacity = opacity.value/100;
    $('compare').setAttribute('aria-pressed',String(on));
  }
  function markView(view) {
    document.querySelectorAll('[data-view]').forEach(b =>
      b.setAttribute('aria-pressed',String(b.dataset.view === view)));
    stage.dataset.pose = view;
  }
  function pose(view, detail='full') {
    compare(false);
    const {target=center, zoom=1} = details[detail] ?? {};
    controls.target.fromArray(target);
    document.querySelectorAll('[data-focus]').forEach(b =>
      b.setAttribute('aria-pressed',String(b.dataset.focus === detail)));
    stage.dataset.focus = detail;
    updateSurface();
    const [az,el] = angles[view].map(THREE.MathUtils.degToRad);
    camera.position.setFromSphericalCoords(span*3,Math.PI/2-el,az).add(controls.target);
    camera.zoom = zoom;
    camera.updateProjectionMatrix();
    controls.update();
    markView(view);
    draw();
  }
  function zoom(factor) {
    camera.zoom = THREE.MathUtils.clamp(camera.zoom*factor,controls.minZoom,controls.maxZoom);
    camera.updateProjectionMatrix();
    draw();
  }
  controls.addEventListener('change', draw);
  controls.addEventListener('start', () => { compare(false); markView('orbit'); });
  document.querySelectorAll('[data-view]').forEach(b =>
    b.addEventListener('click', () => pose(b.dataset.view,
      stage.dataset.focus==='shoulder' ? 'shoulder' : 'full')));
  document.querySelectorAll('[data-focus]').forEach(b =>
    b.addEventListener('click', () => pose(b.dataset.angle || 'front', b.dataset.focus)));
  document.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => {
    mode = b.dataset.mode;
    updateSurface();
    document.querySelectorAll('[data-mode]').forEach(other =>
      other.setAttribute('aria-pressed', String(b===other)));
    draw();
  }));
  $('compare').onclick = () => {
    const show = overlay.hidden;
    if (show) pose('front');
    compare(show);
  };
  opacity.oninput = () => { overlay.style.opacity = opacity.value/100; };
  $('reset').onclick = () => pose('front');
  $('in').onclick = () => zoom(1.2);
  $('out').onclick = () => zoom(1/1.2);
  new ResizeObserver(resize).observe(stage);
  resize();
  pose('front');
  await new Promise(resolve => requestAnimationFrame(resolve));
  $('preview').hidden = true;
  status.textContent = pan && matchMedia('(pointer:fine)').matches
    ? '拖动旋转 · 右键平移 · 滚轮缩放' : '拖动旋转 · 滚轮或双指缩放';
  stage.dataset.ready = 'true';
}

export function showStudy(camera, options) {
  return display(camera,options).catch(error => {
    console.error(error);
    status.textContent = '三维预览不可用，当前为正面渲染图';
    document.querySelectorAll('button').forEach(b => b.disabled = true);
  });
}
