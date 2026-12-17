import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../',import.meta.url));
const [part,...options] = process.argv.slice(2);
if (!['head','humanoid'].includes(part)) {
  throw Error('Usage: node scripts/blender-h6.mjs <head|humanoid> [gpu] [export] [all|view ...]');
}
const binary = process.env.BLENDER_EXE || [
  'D:/Program Files/Steam/steamapps/common/Blender/blender.exe',
  'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe',
  'C:/Program Files (x86)/Steam/steamapps/common/Blender/blender.exe'
].find(existsSync) || 'blender';

// Blender reads resource paths during startup, before it executes Python.
// Use a per-project profile in the child process only.
const work = resolve(root,'.runtime',part==='humanoid' ? 'full-h6' : 'head-h6');
const env = {...process.env};
for (const [key,folder] of Object.entries({
  BLENDER_USER_RESOURCES:'profile', BLENDER_USER_EXTENSIONS:'profile/extensions',
  BLENDER_USER_CONFIG:'profile/config', BLENDER_USER_SCRIPTS:'profile/scripts',
  BLENDER_USER_DATAFILES:'profile/datafiles', OPTIX_CACHE_PATH:'optix', CUDA_CACHE_PATH:'cuda'
})) {
  env[key] = join(work,folder);
  mkdirSync(env[key],{recursive:true});
}
const flags = ['--background','--factory-startup','--disable-autoexec','--python-exit-code','1'];
if (part==='humanoid' && options[0]==='check') {
  flags.push('assets/blender/menghu-humanoid-h6.blend','-P','scripts/check-humanoid-h6.py');
} else {
  flags.push('-P','scripts/blender-'+part+'-h6.py','--',...(options.length ? options : ['draft','front']));
}
const result = spawnSync(binary,flags,{cwd:root,env,stdio:'inherit'});
if (result.error) throw result.error;
process.exitCode = result.status ?? 1;
