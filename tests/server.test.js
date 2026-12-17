import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { once } from 'node:events';
import { request } from 'node:http';
import path from 'node:path';
import { createStaticServer, resolveAsset, ROOT } from '../scripts/serve.mjs';

test('Path resolver forbids encoded traversal, hidden files and malformed URLs',()=>{
  const root=path.join(ROOT,'dist');
  for(const url of['/../package.json','/%2e%2e/package.json','/.env','/a\\..\\file','/%00','/%ZZ'])assert.equal(resolveAsset(root,url),null,url);
  assert.equal(resolveAsset(root,'/'),path.join(root,'index.html'));
  assert.equal(resolveAsset(root,'/assets/main.js?v=1'),path.join(root,'assets','main.js'));
});
test('Local server serves only intended files and rejects invalid methods/hosts',async()=>{
  const root=await mkdtemp(path.join(ROOT,'tests','server-fixture-'));
  await writeFile(path.join(root,'index.html'),'<h1>Test</h1>');
  const server=createStaticServer({root,token:'test-token',bootId:'test-boot'});
  server.listen(0,'127.0.0.1');await once(server,'listening');
  const base=`http://127.0.0.1:${server.address().port}`;
  try{
    const good=await fetch(base+'/');assert.equal(good.status,200);assert.match(await good.text(),/Test/);
    assert.match(good.headers.get('content-security-policy'),/default-src 'self'/);
    assert.match(good.headers.get('content-security-policy'),/connect-src 'self' blob:;/,'Embedded GLB textures can be decoded without allowing remote connections');
    assert.equal((await fetch(base+'/missing.js')).status,404);
    assert.equal((await fetch(base+'/',{method:'POST'})).status,405);
    const forbiddenHost=await new Promise((resolve,reject)=>{const req=request(base+'/',{headers:{Host:'evil.example'}},res=>{res.resume();resolve(res.statusCode);});req.on('error',reject);req.end();});
    assert.equal(forbiddenHost,403);
    assert.equal((await fetch(base+'/__shutdown',{method:'POST'})).status,403);
    const health=await(await fetch(base+'/__health')).json();assert.equal(health.bootId,'test-boot');
    assert.equal((await fetch(base+'/',{method:'HEAD'})).status,200);
  }finally{server.closeAllConnections();await new Promise(r=>server.close(r));await rm(root,{recursive:true});}
});
