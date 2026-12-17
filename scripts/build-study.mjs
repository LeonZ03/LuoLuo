import { build } from 'vite';
import { readFile, writeFile, mkdir, copyFile, cp } from 'node:fs/promises';
import { gzipSync } from 'node:zlib';
import { resolve } from 'node:path';

// Embed the exact GLB so the viewer also works from a local file without a web server.
export async function buildStudy(part) {
  const study = part+'-h6';
  const src = 'docs/model-review/'+study;
  const out = 'public/studies/'+study;
  const report = JSON.parse(await readFile(src+'/build-report.json','utf8'));
  const model = '/models/'+part+'.glb';
  const blend = 'menghu-'+study+'.blend';
  const glb = await readFile(src+model);
  const result = await build({
    configFile:false, publicDir:false,
    build:{
      lib:{entry:resolve('studies',study,'main.js'),formats:['iife'],name:'StudyView'},
      write:false, minify:true, target:'es2022'
    }
  });
  const bundle = [result].flat()[0].output.find(item => item.isEntry).code;
  if (!bundle.includes('H6_BINARY_PAYLOAD')) throw Error('Missing embedded GLB placeholder');
  await mkdir(out+'/models',{recursive:true});
  await writeFile(out+'/viewer.js', bundle.replace('H6_BINARY_PAYLOAD',gzipSync(glb).toString('base64')));
  await writeFile(out+model, glb);
  for (const [from,to] of [
    ['studies/'+study+'/index.html','index.html'],
    ['studies/model-viewer.css','style.css'],
    ['assets/blender/'+blend,blend],
    [src+'/renders/front.png','front.png'],
    [report.reference ?? report.source_reference,'concept.png']
  ]) await copyFile(from,out+'/'+to);
  if (part==='humanoid') {
    await copyFile('docs/references/approved/humanoid-preview-decoded.png',out+'/reference.png');
  }
  await cp(out,'dist/studies/'+study,{recursive:true});
  if (part==='humanoid') await copyFile('public/index.html','dist/index.html');
  console.log('Ready: '+resolve(out,'index.html'));
}
