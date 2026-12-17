import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { gunzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';

const origin = 'https://luoluo.leonz03.dpdns.org';
const revision = execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
const model = await readFile('docs/model-review/humanoid-h6/models/humanoid.glb');
const hash = createHash('sha256').update(model).digest('hex').slice(0,12);
async function check(path) {
  const r = await fetch(origin+path,{redirect:'error',signal:AbortSignal.timeout(120000)});
  assert.equal(r.status,200, path+' returned HTTP '+r.status);
  return r;
}
const live = await (await check('/version.json')).json();
assert.equal(live.revision,revision,'Production deployment does not match HEAD');
assert.equal(live.model,'/assets/menghu-'+hash+'.glb');
const html = await (await check('/')).text();
assert.match(html,/<title>猛虎王 · 百变机兽之洛洛历险记 · 角色档案<\/title>/);
const payload = Buffer.from(await (await check(live.model+'.gz')).arrayBuffer());
const glb = payload[0]===31 ? gunzipSync(payload,{maxOutputLength:model.length}) : payload;
assert.ok(model.equals(glb),'Published model differs from the repository GLB');
console.log('Verified',origin,live.revision,glb.length,'GLB bytes');
