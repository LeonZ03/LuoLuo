import { build } from 'vite';
import { readFile, writeFile, readdir, stat } from 'node:fs/promises';
import { resolve } from 'node:path';
import { execFileSync } from 'node:child_process';
import { gzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';

const model = await readFile('docs/model-review/humanoid-h6/models/humanoid.glb');
const modelHash = createHash('sha256').update(model).digest('hex').slice(0,12);
const modelPath = '/assets/menghu-' + modelHash + '.glb';
const revision = process.env.CF_PAGES_COMMIT_SHA || process.env.GITHUB_SHA ||
  (() => { try { return execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim(); }
    catch { return 'local'; } })();

// Publish the character archive only. Blender projects and the offline viewers stay local.
await build({
  root: resolve('site'), configFile:false, publicDir:false,
  define: {__MODEL_PATH__: JSON.stringify(modelPath)},
  build: {outDir: resolve('dist'), emptyOutDir:true, target:'es2022', assetsInlineLimit:0, chunkSizeWarningLimit:800}
});
await writeFile('dist' + modelPath, model);
await writeFile('dist' + modelPath + '.gz', gzipSync(model,{level:9}));
await writeFile('dist/version.json',JSON.stringify({revision, model:modelPath})+'\n');
await writeFile('dist/404.html','<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>未找到档案</title><a href="/">返回洛洛历险记角色档案</a></html>');
await writeFile('dist/_headers', `/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  X-Frame-Options: DENY
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
/assets/*
  Cache-Control: public, max-age=31536000, immutable
/
  Cache-Control: no-cache
/version.json
  Cache-Control: no-store
`);
for (const path of await readdir('dist',{recursive:true})) {
  if ((await stat(resolve('dist',path))).size >= 25*1024*1024) throw Error('Pages asset too large: '+path);
}
console.log('Pages', revision, modelPath);
