import { chromium } from '@playwright/test';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import { gunzipSync } from 'node:zlib';
import assert from 'node:assert/strict';

export async function verifyStudy(part) {
  const figure = part==='humanoid';
  const study = part+'-h6';
  const src = 'docs/model-review/'+study;
  const preview = 'public/studies/'+study;
  const work = figure ? '.runtime/full-h6' : '.runtime/head-h6';
  const model = '/models/'+part+'.glb';
  const project = '/menghu-'+study+'.blend';
  await mkdir(work, {recursive:true});
  const audit = JSON.parse(await readFile(src+'/build-report.json','utf8'));
  assert.equal(audit.revision,figure ? 'Humanoid H6.2' : 'H6.1');
  const file = await readFile(src+model);
  const blend = await readFile('assets/blender'+project);
  assert.equal(file.toString('ascii',0,4),'glTF');
  assert.equal(file.readUInt32LE(8), file.length);
  const gltf = JSON.parse(file.subarray(20,20+file.readUInt32LE(12)).toString());
  assert.equal(gltf.scenes.length,1);
  assert.equal(gltf.meshes.length,audit.meshes);
  assert.ok(!gltf.animations && !gltf.cameras && !gltf.images);
  const nodes = gltf.nodes.filter(n => n.mesh !== undefined);
  assert.deepEqual(nodes.map(n=>n.name).sort(), audit.audit.map(n=>n.name).sort());
  assert.ok(!gltf.skins && !gltf.extensions?.KHR_lights_punctual);
  if (figure) {
    assert.equal(gltf.nodes.length-nodes.length,audit.groups);
    assert.deepEqual(gltf.scenes[0].nodes.map(i=>gltf.nodes[i].name),['MH6_Root']);
    const children = name => gltf.nodes.find(n=>n.name==='MH6_'+name).children.map(i=>gltf.nodes[i]);
    const cage = JSON.parse(await readFile(src+'/shoulder-cage.json','utf8'));
    const assembly = JSON.parse(await readFile(src+'/assembly.json','utf8'));
    assert.equal(assembly.triangles,audit.triangles);
    assert.ok(assembly.tail_clear_of_limbs && !assembly.detached_parts.length);
    assert.equal(assembly.tail_seated,true);
    assert.equal(assembly.grip_fingers,3);
    assert.equal(assembly.talons_per_side,4);
    assert.equal(assembly.grounded_pads,8);
    assert.equal(cage.quads.length,assembly.mantle_quads_per_side);
    assert.ok(cage.quads.every(f=>f.length===4 && new Set(f).size===4));
    assert.equal(cage.positions.length/3,audit.audit.find(o=>o.name===cage.name).controls);
    const head = children('Head');
    const portrait = JSON.parse(await readFile('docs/model-review/head-h6/build-report.json','utf8'));
    assert.deepEqual(head.map(n=>n.name).sort(),portrait.audit.map(n=>n.name).sort());
    assert.ok(head.every(n=>n.scale.every(v=>Math.abs(v-.51)<1e-6)));
    for (const item of portrait.audit) {
      const actual = audit.audit.find(n=>n.name===item.name);
      assert.equal(actual.triangles,item.triangles);
      assert.equal(actual.controls,item.controls);
    }
    for (const id of ['L_','R_']) {
      for(const chain of [['Arm','Forearm','Hand'],['Thigh','Shin','Foot']]){
        const [root,mid,end] = chain.map(s=>id+s);
        assert.ok(children(root).some(n=>n.name==='MH6_'+mid));
        assert.ok(children(mid).some(n=>n.name==='MH6_'+end));
      }
    }
  } else {
    assert.ok(gltf.nodes.every(n=>n.name.startsWith('MHW_H6_') && n.mesh !== undefined));
  }
  assert.ok(audit.audit.every(item => !item.self_intersections && !item.open_or_nonmanifold
    && !item.degenerate && item.volume>0));
  const count = gltf.meshes.flatMap(m=>m.primitives).reduce((n,p)=>n+gltf.accessors[p.indices].count/3,0);
  assert.equal(count,audit.triangles);
  {
    const base = preview;
    assert.ok(file.equals(await readFile(base+model)));
    assert.ok(blend.equals(await readFile(base+project)));
    const js = await readFile(base+'/viewer.js','utf8');
    const start = js.indexOf('H4sI');
    assert.ok(start > 0);
    const embedded = js.slice(start,js.indexOf(js[start-1],start));
    assert.ok(file.equals(gunzipSync(Buffer.from(embedded,'base64'))));
  }
  if (process.argv.includes('--assets-only')) {
    console.log(audit.revision, audit.meshes, 'meshes,', count, 'triangles. Offline copies match.');
    return;
  }

  const executablePath = [process.env.BROWSER_EXE, 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p => p && existsSync(p));
  const browser = await chromium.launch({executablePath,headless:true,args:[
    '--enable-webgl','--enable-unsafe-swiftshader','--use-angle=swiftshader'
  ]});
  const errors = [];
  try {
    const page = await browser.newPage({viewport:{width:1250,height:930}});
    page.setDefaultTimeout(120000);
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
    page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('Unexpected request '+r.url())});
    await page.goto(pathToFileURL(resolve(preview,'index.html')).href, {timeout:90000});
    await page.waitForSelector('#stage[data-ready="true"]',{timeout:90000});
    const button = (attr, mode) => page.locator('button[data-'+attr+'="'+mode+'"]');
    const stage = page.locator('#stage');
    const views = ['front','side','top','back','low','three_quarter'];
    if (figure) views.push('bottom');
    for (const view of views) {
      await button('view',view).click();
      assert.equal(await stage.getAttribute('data-pose'),view);
      if (['front','three_quarter'].includes(view)) await page.screenshot({path:work+'/web-'+view+'.png'});
    }
    if(figure) {
      await button('focus','shoulder').click();
      // Capture the same isolated component in paint and source topology modes.
      const bounds = await stage.boundingBox();
      const size = Math.floor(Math.min(bounds.width,bounds.height));
      const clip={x:Math.floor(bounds.x+(bounds.width-size)/2),y:Math.ceil(bounds.y),width:size,height:size};
      for (const [view,mode,name] of [
        ['front','paint','front'],['three_quarter','paint','angle'],['side','paint','side'],
        ['bottom','paint','inside'],['three_quarter','wire','wire'],['side','wire','flow']
      ]) {
        await button('view',view).click();
        await button('mode',mode).click();
        assert.equal(await stage.getAttribute('data-focus'),'shoulder');
        assert.equal(await stage.getAttribute('data-surface'),mode==='wire'?'quads':'paint');
        await page.evaluate(()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok()))));
        await page.screenshot({path:work+'/mantle-'+name+'.png',clip});
      }
      await button('mode','paint').click();
      for (const focus of ['head','chest','hand','mount','legs','full']) {
        await button('focus',focus).click();
        assert.equal(await stage.getAttribute('data-focus'),focus);
        if (focus==='head' || focus==='hand' || focus==='mount') await page.screenshot({path:work+'/web-'+focus+'.png'});
      }
    }
    for(const mode of ['clay','wire','paint']){
      await button('mode',mode).click();
      assert.equal(await button('mode',mode).getAttribute('aria-pressed'),'true');
    }
    await page.locator('#compare').click();
    assert.equal(await page.locator('#overlay').isVisible(),true);
    assert.equal(await stage.getAttribute('data-pose'),'front');
    if(figure) await page.screenshot({path:work+'/web-overlay.png'});
    const first = await page.locator('#overlay').boundingBox();
    await page.locator('#in').click();
    await page.waitForFunction(w => document.getElementById('overlay').getBoundingClientRect().width > w,first.width);
    const b = await stage.boundingBox();
    await page.mouse.move(b.x+b.width/2,b.y+b.height/2);
    await page.mouse.down();
    await page.mouse.move(b.x+b.width*.67,b.y+b.height*.6,{steps:4});
    await page.mouse.up();
    assert.equal(await stage.getAttribute('data-pose'),'orbit');
    assert.equal(await page.locator('#overlay').isVisible(),false);
    await page.locator('#reset').click();
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:work+'/web-mobile.png',fullPage:true});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(errors,[]);
    if(process.argv.includes('--viewer-only')) {
      console.log('Preview passed',study);
      return;
    }
    const width = figure ? 528 : 600, height = figure ? 640 : 600;
    await page.setViewportSize({width:width*3,height:height*2});
    const renders = figure ? ['front','three_quarter','back','side','rear_quarter','clay'] :
      ['front','three_quarter','side','back_three_quarter','back','top'];
    const cells = renders.map(name => '<img width="'+width+'" height="'+height+'" alt="'+name+
      '" src="'+pathToFileURL(resolve(src,'renders',name+'.png')).href+'">');
    await page.setContent('<style>body{margin:0}section{display:flex}</style>'+
      '<section>'+cells.slice(0,3).join('')+'</section><section>'+cells.slice(3).join('')+'</section>');
    await page.evaluate(()=>Promise.all([...document.images].map(image => image.decode())));
    await page.screenshot({path:src+'/views.png'});
    await page.locator('section').first().screenshot({path:src+'/preview.png'});
    assert.deepEqual(errors,[]);
    const report={meshes:gltf.meshes.length,triangles:count,materials:gltf.materials.length,glb_bytes:file.length,
      passed:true,checks:['closed parts','offline GLB parity','desktop','mobile','six views','shading','overlay','zoom','orbit']};
    const compose = async (sources,w,h,dest) => {
      await page.setViewportSize({width:3*w,height:h*Math.ceil(sources.length/3)});
      const images=sources.map(f=>'<img width="'+w+'" height="'+h+'" src="'+pathToFileURL(resolve(f)).href+'">');
      await page.setContent('<style>body{margin:0;display:grid;grid-template-columns:repeat(3,1fr)}</style>'+images.join(''));
      await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
      await page.screenshot({path:src+'/'+dest+'.png'});
    };
    if(figure) {
      report.groups = audit.groups;
      report.checks.push('H6.1 head assembly','arm and leg pivots','bottom view',
        'detail views','isolated mantle','Blender control quads','tail seating and clearance','three fingers and four talons per hand');
      await compose(['front','angle','side','inside','wire','flow'].map(n=>work+'/mantle-'+n+'.png'),
        472,472,'shoulder');
      for(const view of Object.keys(audit.angles)){
        const frame = await readFile(resolve(src,'renders',view+'.png'));
        assert.equal(frame.readUInt32BE(16),1320);
        assert.equal(frame.readUInt32BE(20),1600);
      }
    }
    await writeFile(src+'/verification.json',JSON.stringify(report,null,2)+'\n');
    console.log(report);
  } finally {
    await browser.close();
  }
}
