import http from 'node:http';
import { createReadStream, existsSync, statSync, writeFileSync, mkdirSync, unlinkSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { randomBytes, createHash, timingSafeEqual } from 'node:crypto';

export const ROOT=fileURLToPath(new URL('../',import.meta.url));
export const PROJECT_ID=createHash('sha256').update(ROOT.toLowerCase()).digest('hex').slice(0,16);
const MIME={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.glb':'model/gltf-binary','.ico':'image/x-icon'};
export function resolveAsset(root,requestUrl){
  let pathname;try{pathname=decodeURIComponent(requestUrl.split('?')[0]);}catch{return null;}
  if(pathname.includes('\0')||pathname.includes('\\')||pathname.split('/').some(p=>p==='..'||p.startsWith('.')))return null;
  const full=path.resolve(root,'.'+(pathname==='/'?'/index.html':pathname));
  if(full!==root&&!full.startsWith(root+path.sep))return null;
  return full;
}
export function createStaticServer({root=path.join(ROOT,'dist'),token='',bootId='',onStop=()=>{}}={}){
  const server=http.createServer((req,res)=>{
    const host=req.headers.host?.split(':')[0];
    if(!['127.0.0.1','localhost'].includes(host)){res.writeHead(403);res.end('Forbidden host');return;}
    res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','no-referrer');res.setHeader('Cross-Origin-Resource-Policy','same-origin');
    // GLTFLoader reads embedded GLB textures through local Blob URLs.
    res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'");
    if(req.url==='/__health'&&req.method==='GET'){res.writeHead(200,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(JSON.stringify({app:'luoluo-mech-archive',projectId:PROJECT_ID,pid:process.pid,bootId}));return;}
    if(req.url==='/__shutdown'&&req.method==='POST'){
      const supplied=String(req.headers['x-local-token']||''),a=Buffer.from(supplied),b=Buffer.from(token);
      if(!token||a.length!==b.length||!timingSafeEqual(a,b)){res.writeHead(403);res.end('Forbidden');return;}
      res.writeHead(200);res.end('Stopping');setTimeout(()=>server.close(onStop),30);return;
    }
    if(!['GET','HEAD'].includes(req.method)){res.writeHead(405,{'Allow':'GET, HEAD'});res.end('Method not allowed');return;}
    const file=resolveAsset(root,req.url);
    if(!file){res.writeHead(403);res.end('Forbidden path');return;}
    if(!existsSync(file)||!statSync(file).isFile()){res.writeHead(404);res.end('Not found');return;}
    res.writeHead(200,{'Content-Type':MIME[path.extname(file).toLowerCase()]||'application/octet-stream','Cache-Control':file.includes(`${path.sep}assets${path.sep}`)?'public, max-age=31536000, immutable':'no-cache'});
    if(req.method==='HEAD'){res.end();return;}
    const stream=createReadStream(file);stream.on('error',()=>res.destroy());stream.pipe(res);
  });return server;
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  if(!existsSync(path.join(ROOT,'dist','index.html'))){console.error('No production build. Run npm run build first.');process.exit(1);}
  const port=Number(process.env.PORT||4173);
  if(!Number.isInteger(port)||port<1024||port>65535){console.error('PORT must be an integer from 1024 to 65535.');process.exit(1);}
  const token=process.env.LUOLUO_TOKEN||randomBytes(32).toString('hex'),bootId=process.env.LUOLUO_BOOT_ID||randomBytes(16).toString('hex');
  const runtime=path.join(ROOT,'.runtime'),metadata=path.join(runtime,'server.json');mkdirSync(runtime,{recursive:true});
  const cleanup=()=>{try{const m=JSON.parse(readFileSync(metadata,'utf8'));if(m.bootId===bootId)unlinkSync(metadata);}catch{}};
  const server=createStaticServer({token,bootId,onStop:()=>{cleanup();process.exit(0);}});
  server.on('error',err=>{console.error(err.code==='EADDRINUSE'?`Port ${port} is already occupied. Nothing was stopped.`:err.message);process.exit(1);});
  server.listen(port,'127.0.0.1',()=>{writeFileSync(metadata,JSON.stringify({pid:process.pid,port,token,bootId,projectId:PROJECT_ID,startedAt:new Date().toISOString()},null,2));console.log(`LuoLuo is ready: http://127.0.0.1:${port}/ (PID ${process.pid}; local only)`);});
  for(const signal of['SIGINT','SIGTERM'])process.on(signal,()=>server.close(()=>{cleanup();process.exit(0);}));
}
