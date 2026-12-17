import { readFileSync, existsSync } from 'node:fs';
import path from 'node:path';
import { ROOT, PROJECT_ID } from './serve.mjs';
const file=path.join(ROOT,'.runtime','server.json');
if(!existsSync(file)){console.log('No recorded LuoLuo server. Nothing was stopped.');process.exit(0);}
try{
  const meta=JSON.parse(readFileSync(file,'utf8'));
  if(!Number.isInteger(meta.port)||meta.port<1024||meta.port>65535)throw new Error('Invalid saved port');
  const base=`http://127.0.0.1:${meta.port}`;
  const health=await(await fetch(base+'/__health',{signal:AbortSignal.timeout(1500)})).json();
  if(health.projectId!==PROJECT_ID||health.bootId!==meta.bootId||health.pid!==meta.pid)throw new Error('Server identity does not match; refusing to stop it.');
  const response=await fetch(base+'/__shutdown',{method:'POST',headers:{'X-Local-Token':meta.token},signal:AbortSignal.timeout(2000)});
  if(!response.ok)throw new Error(`Stop request failed: HTTP ${response.status}`);
  console.log(`Stopped LuoLuo server (PID ${meta.pid}).`);
}catch(error){console.error(`Nothing else was stopped: ${error.message}`);process.exitCode=1;}
