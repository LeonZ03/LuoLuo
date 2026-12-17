import portrait from './art/portrait.webp';
import hand from './art/hand.webp';
import mount from './art/mount.webp';

const $ = selector => document.querySelector(selector);
const all = selector => document.querySelectorAll(selector);
const roster = {
  beasts: ['猛虎王','狂野猩','暴龙神','金铁兽','绿豹兽','蓝毒兽'],
  cars: ['霹雳火','急先锋','力霸天','冲击波','龙卷风','超音速','风火轮']
};
const factions = {beasts:'猛兽族', cars:'机车族'};
const available = '猛虎王';

function select(name) {
  const clan = document.body.dataset.clan;
  const locked = name !== available;
  document.body.classList.toggle('locked',locked);
  for (const el of all('#bio,.stage')) el.hidden = locked;
  for (const el of all('#sealed,.seal')) el.hidden = !locked;
  $('#hero').textContent = $('#hero').dataset.name = name;
  $('#hero').setAttribute('aria-label',name);
  $('#rank').textContent = factions[clan];
  all('.card').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.name === name)));
  document.title = name + ' · 百变机兽之洛洛历险记 · 角色档案';
}
function changeClan(clan) {
  document.body.dataset.clan = clan;
  all('[data-faction]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.faction===clan)));
  const names = roster[clan];
  $('#cards').replaceChildren(...names.map(name=>{
    const b = document.createElement('button');
    const locked = name!==available;
    b.className = 'card '+(locked?'closed':'open');
    b.dataset.name = name;
    b.setAttribute('aria-label',locked ? name+'，未解锁' : name);
    b.innerHTML = (locked ? '<svg aria-hidden="true"><use href="#lock"/></svg>'
      : '<span class="portrait"><img alt="" src="'+portrait+'"></span>') +
      '<span class="cardname">'+name+'</span>' +
      (locked ? '<span class="state">未解锁</span>' : '');
    b.onclick = () => {
      select(name);
      if ($('#cards').scrollWidth > $('#cards').clientWidth) {
        b.scrollIntoView({block:'nearest',inline:'nearest'});
      }
    };
    return b;
  }));
  $('#cards').scrollLeft=0;
  select(names[0]);
}
for (const b of all('[data-faction]')) b.onclick = () => {
  if (b.getAttribute('aria-pressed')!=='true') changeClan(b.dataset.faction);
};
$('#back').onclick = () => {changeClan('beasts'); $('[data-faction=beasts]').focus()};
changeClan('beasts');

const sheet = $('dialog');
const entries = {
  storm:['猛虎王 · 绝招','暴风星云裂','猛虎王挥动双手的剑齿，借高速突进发动攻击。','霹雳火和急先锋的合击绝技「流影电光闪」能克制这一招。'],
  wings:['猛虎王 · 绝招','猛虎天翼','猛虎王跃起后展开背翼，能在空中短暂飞行。'],
  help:['百变机兽之洛洛历险记','操作说明','选择猛兽族或机车族，再点选下方的角色。当前开放猛虎王的人形档案。','拖动模型旋转，滚动鼠标或双指捏合缩放。点选头部、手部或尾根可近看，点全身恢复。','键盘聚焦模型后，用方向键旋转，＋ 和 − 缩放，Home 复位。']
};
function describe(entry) {
  const [tag,title,...paragraphs] = entries[entry];
  $('#sheetTag').textContent = tag;
  $('#sheetTitle').textContent = title;
  $('#copy').replaceChildren(...paragraphs.map(text=>{
    const p=document.createElement('p');p.textContent=text;return p;
  }));
  sheet.showModal();
}
all('[data-move]').forEach(b=>b.onclick=()=>describe(b.dataset.move));
$('#help').onclick = ()=>describe('help');
$('#dismiss').onclick = ()=>sheet.close();
sheet.onclick = e=>{
  const r=sheet.getBoundingClientRect();
  if (e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) sheet.close();
};
const screenButton = $('#fullscreen');
screenButton.hidden = !document.fullscreenEnabled;
screenButton.onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
document.addEventListener('fullscreenchange',()=>{
  const full=!!document.fullscreenElement;
  screenButton.title=full?'退出全屏':'全屏查看';
  screenButton.setAttribute('aria-label',screenButton.title);
  screenButton.querySelector('use').setAttribute('href',full?'#collapse':'#expand');
});

const viewport = $('#viewport');
const controls = all('[data-action]');
const image = $('#poster');
const stills = {full:image.src,head:portrait,hand,mount};
const views = all('.views button');
function previewOnly() {
  viewport.dataset.state='poster';
  image.hidden=false;
  $('#status').textContent='静态预览';
  controls.forEach(b=>b.disabled=true);
  for(const b of views){
    b.disabled=false;
    b.onclick=()=>{
      const key=b.dataset.action;
      image.src=stills[key];
      image.alt='猛虎王'+b.textContent+'渲染图';
      viewport.dataset.focus=key;
      views.forEach(option=>option.setAttribute('aria-pressed',String(option===b)));
    };
  }
  const focus=viewport.dataset.focus || 'full';
  document.querySelector('.views [data-action="'+focus+'"]').click();
}
controls.forEach(b=>b.disabled=true);
import('./figure.js').then(async ({show})=>{
  const apply = await show(viewport,previewOnly);
  $('#poster').hidden=true;
  $('#status').textContent='拖动旋转';
  controls.forEach(b=>{
    b.disabled=false;
    b.onclick=()=>apply(b.dataset.action);
  });
  viewport.dataset.state='ready';
}).catch(previewOnly);
