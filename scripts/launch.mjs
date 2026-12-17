import { spawn } from 'node:child_process';
import { mkdirSync, openSync, closeSync, existsSync } from 'node:fs';
import path from 'node:path';
import { randomBytes } from 'node:crypto';
import { ROOT, PROJECT_ID } from './serve.mjs';
const port=Number(process.env.PORT||4173),base=`http://127.0.0.1:${port}`;
if(!Number.isInteger(port)||port<1024||port>65535){console.error('Invalid PORT.');process.exit(1);}
if(!existsSync(path.join(ROOT,'dist','index.html'))){console.error('Run npm run build before launch.');process.exit(1);}
let existing;
try{const response=await fetch(base+'/__health',{signal:AbortSignal.timeout(1000)});existing=await response.json();}catch{}
if(existing?.app==='luoluo-mech-archive'&&existing.projectId===PROJECT_ID){console.log(`Already running: ${base}/ (PID ${existing.pid})`);process.exit(0);}
const runtime=path.join(ROOT,'.runtime');mkdirSync(runtime,{recursive:true});
const stdout=openSync(path.join(runtime,'server.log'),'a'),stderr=openSync(path.join(runtime,'server-error.log'),'a');
const bootId=randomBytes(16).toString('hex');
const child=spawn(process.execPath,[path.join(ROOT,'scripts','serve.mjs')],{cwd:ROOT,detached:true,windowsHide:true,stdio:['ignore',stdout,stderr],env:{...process.env,PORT:String(port),LUOLUO_TOKEN:randomBytes(32).toString('hex'),LUOLUO_BOOT_ID:bootId}});
child.on('error',err=>{console.error(err.message);process.exitCode=1;});child.unref();closeSync(stdout);closeSync(stderr);
for(let i=0;i<25;i++){
  await new Promise(resolve=>setTimeout(resolve,200));
  try{const health=await(await fetch(base+'/__health',{signal:AbortSignal.timeout(700)})).json();if(health.bootId===bootId&&health.projectId===PROJECT_ID){console.log(`Started: ${base}/ (PID ${health.pid})`);console.log('Stop this project server with: npm run stop');process.exit(0);}}catch{}
}
console.error('The server did not become ready. Check .runtime/server-error.log; no unrelated process was stopped.');process.exit(1);
