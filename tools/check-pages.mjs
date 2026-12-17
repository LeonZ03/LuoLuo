import { chromium } from '@playwright/test';
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { existsSync } from 'node:fs';
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { gunzipSync } from 'node:zlib';
import { createStaticServer } from '../scripts/serve.mjs';

const out='.runtime/website';
await mkdir(out,{recursive:true});
const {model}=JSON.parse(await readFile('dist/version.json','utf8'));
const src=await readFile('docs/model-review/humanoid-h6/models/humanoid.glb');
assert.ok(src.equals(await readFile('dist'+model)));
assert.ok(src.equals(gunzipSync(await readFile('dist'+model+'.gz'))));
const server=createStaticServer({token:'test-local',bootId:'pages'});
server.listen(0,'127.0.0.1');
await once(server,'listening');
const origin='http://127.0.0.1:'+server.address().port;
const executablePath = [process.env.BROWSER_EXE,'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe'].find(p=>p && existsSync(p));
let browser;
try {
  browser=await chromium.launch({executablePath,args:['--enable-webgl','--enable-unsafe-swiftshader','--use-angle=swiftshader']});
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  page.setDefaultTimeout(45000);
  const errors=[];
  page.on('pageerror',e=>{console.error(e);errors.push(e.message)});
  page.on('console',m=>{if(m.type()==='error') {console.error(m.text());errors.push(m.text())}});
  page.on('request',r=>{if(!r.url().startsWith(origin)) errors.push('External resource '+r.url())});
  if(process.argv.includes('--posters')) await page.addInitScript(()=>{
    const original=HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext=function(type,props){
      return original.call(this,type,type==='webgl2'?{...props,preserveDrawingBuffer:true}:props);
    };
  });
  await page.goto(origin);
  const viewport=page.locator('#viewport');
  const click=sel=>page.locator(sel).click();
  await page.waitForSelector('#viewport[data-state]');
  assert.equal(await viewport.getAttribute('data-state'),'ready');
  if(process.argv.includes('--posters')){
    // Render the exact default and close-up views against transparency for non-WebGL visitors.
    const frames=[['figure','full',1020,1314],['portrait','head',600,600],['hand','hand',900,900],['mount','mount',900,900]];
    for(const [file,pose,width,height] of frames){
      await page.addStyleTag({content:'#viewport{position:fixed!important;inset:0 auto auto 0!important;width:'+width+'px!important;height:'+height+'px!important;z-index:10}'});
      const data=await page.evaluate(async pose=>{
        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
        document.querySelector('[data-action="'+pose+'"]').click();
        return new Promise(r=>requestAnimationFrame(()=>r(document.querySelector('canvas').toDataURL('image/webp',.95))));
      },pose);
      const buffer=Buffer.from(data.split(',')[1],'base64');
      assert.ok(buffer.length>10000);
      await writeFile('site/art/'+file+'.webp',buffer);
      console.log(file,buffer.length);
    }
  }else{
    const snap=async (name,width,height)=>{
      await page.setViewportSize({width,height});
      await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
      await page.screenshot({path:out+'/'+name+'.png',fullPage:true});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+' horizontal overflow');
    };
    // Decorative lettering must not repeat the character name in a screen reader.
    const namedHeading=name=>page.getByRole('heading',{name,exact:true,level:1}).count();
    assert.equal(await namedHeading('猛虎王'),1);
    await snap('desktop',1440,900);
    await snap('laptop',1280,720);
    await snap('phone',390,844);
    assert.ok(await page.getByRole('button',{name:'狂野猩，未解锁'}).isVisible());
    assert.ok(await page.evaluate(()=>document.querySelector('#cards').getBoundingClientRect().bottom<=innerHeight+1));
    await snap('small',360,740);
    await snap('tablet',768,1024);
    await snap('landscape',915,412);
    await page.setViewportSize({width:1366,height:810});
    for(const pose of ['hand','mount','head','full']){
      await click('[data-action='+pose+']');
      assert.equal(await viewport.getAttribute('data-focus'),pose);
      if(pose==='hand'||pose==='mount'){
        await page.screenshot({path:out+'/'+pose+'.png'});
        if(pose==='mount'){
          await snap('mount-mobile',390,844);
          await page.setViewportSize({width:1366,height:810});
        }
      }
    }
    const box=await viewport.boundingBox();
    const x=box.x+box.width/2,y=box.y+box.height/2;
    const before=await viewport.screenshot();
    await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+140,y+10,{steps:3});await page.mouse.up();
    assert.ok(!before.equals(await viewport.screenshot()));
    for(const cmd of ['next','prev','in','out','reset'])await click('[data-action='+cmd+']');
    await click('[data-action=in]');
    await page.waitForSelector('#viewport[data-cropped]');
    assert.equal(await page.locator('.platform').isVisible(),false);
    await click('[data-action=reset]');
    await page.waitForSelector('#viewport:not([data-free]) .platform');
    await page.locator('canvas').press('ArrowRight');
    for(const sel of ['[data-move=storm]','[data-move=wings]','#help']){
      await click(sel);
      assert.ok(await page.locator('dialog').isVisible());
      await page.keyboard.press('Escape');
    }
    assert.equal(await page.locator('.closed').count(),5);
    await click('[data-name="狂野猩"]');
    assert.equal(await page.locator('#hero').textContent(),'狂野猩');
    await click('[data-faction=cars]');
    assert.equal(await page.locator('.closed').count(),7);
    await snap('locked',1280,800);
    await snap('locked-mobile',375,812);
    await click('#cards [data-name="急先锋"]');
    assert.equal(await page.locator('#hero').textContent(),'急先锋');
    assert.equal(await namedHeading('急先锋'),1);
    await click('#back');
    assert.ok(await page.locator('canvas').isVisible());
    await page.addInitScript(()=>{HTMLCanvasElement.prototype.getContext=()=>null});
    await page.reload();
    await page.waitForSelector('[data-state=poster]');
    for(const pose of ['head','hand','mount','full']){
      await click('[data-action='+pose+']');
      assert.equal(await viewport.getAttribute('data-focus'),pose);
      await page.locator('#poster').evaluate(img=>img.decode());
      assert.ok(await page.locator('#poster').evaluate(img=>img.naturalWidth>0));
    }
    await click('[data-faction=cars]');
    assert.ok(await page.locator('#sealed').isVisible());
    console.log('Pages passed. Desktop, mobile, detail views, controls, both factions, poster and GLB match.');
  }
  assert.deepEqual(errors,[]);
}finally{
  await browser?.close();
  server.closeAllConnections();
  server.close();
}
