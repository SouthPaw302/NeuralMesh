'use strict';

(() => {
 const $ = id => document.getElementById(id);
 const views = [...document.querySelectorAll('[data-view]')];
 const navigation = [...document.querySelectorAll('[data-view-target]')];
 const feedLists = [...document.querySelectorAll('[data-feed-list]')];
 const repositories = ['NeuralMesh', 'Lume', 'GodRender'];
 const kinds = {mesh:'mint', brain:'aqua', research:'violet', browser:'amber', warning:'coral'};
 const mobile = window.matchMedia('(max-width: 860px)');
 let events = [], paused = false, projectRequest = 0, inspectorOpener=null;

 function setCollapsed(which, collapsed) {
  const nav = which === 'nav';
  const button = $(nav ? 'toggleNav' : 'toggleMonitor');
  $('cabin').classList.toggle(which + '-collapsed', collapsed);
  if (!nav&&collapsed) $('cabin').classList.remove('inspector-drawer');
  if (!nav) $('openInspector').setAttribute('aria-expanded',String(!collapsed));
  $(nav ? 'navigationContent' : 'monitorContent').hidden = collapsed;
  button.setAttribute('aria-expanded', String(!collapsed));
  button.textContent = nav === collapsed ? '›' : '‹';
 }

 function closeInspector(restoreFocus=false) {
  setCollapsed('monitor',true);
  if (restoreFocus&&inspectorOpener) inspectorOpener.focus();
  inspectorOpener=null;
 }

 function show(view, focus = true) {
  if (!views.some(section => section.dataset.view === view)) return;
  for (const section of views) section.hidden = section.dataset.view !== view;
  if (view !== 'brain' && $('cabin').classList.contains('inspector-drawer')) closeInspector();
  document.querySelector('.inspector').hidden = view !== 'brain';
  const navView=views.find(section=>section.dataset.view===view)?.classList.contains('project-view')?'projects':view;
  for (const control of navigation.filter(control => control.classList.contains('nav-item'))) {
   if (control.dataset.viewTarget === navView) control.setAttribute('aria-current','page');
   else control.removeAttribute('aria-current');
  }
  if (view==='brain') window.meshGraph?.draw();
  if (['research','activity','tools'].includes(view)) $('advancedNav').open=true;
  else if (['chat','projects','brain','help','accounts'].includes(view)) $('advancedNav').open=false;
  if (view!=='brain') closeInspector();
  const dock=$('ecosystemDock');if(dock) dock.hidden=view==='chat';
  document.dispatchEvent(new CustomEvent('nexus:view',{detail:view}));
  if (view === 'chat') $('messages').scrollTop = $('messages').scrollHeight;
  if (focus) views.find(section => !section.hidden)?.querySelector('h1')?.focus();
 }

 function statusText(id, value, active = false) {
  const label = $(id);
  label.textContent = value;
  const panel = label.closest('.system');
  if (panel) panel.dataset.active = String(active);
 }

 function time(value) {
  return new Intl.DateTimeFormat(undefined,{hour:'numeric',minute:'2-digit',second:'2-digit'}).format(value);
 }

 function empty(list, label) {
  const row = document.createElement('li');
  row.className = 'empty';
  row.textContent = label;
  list.append(row);
 }

 function eventRow(entry) {
  const row = document.createElement('li'), timestamp = document.createElement('time');
  row.className = kinds[entry.kind] ?? 'aqua';
  const content = document.createElement(entry.url ? 'a' : entry.view ? 'button' : 'span');
  content.textContent = entry.label;
  if (entry.url) {
   content.href = entry.url;
   content.target = '_blank';
   content.rel = 'noopener noreferrer';
  } else if (entry.view) {
   content.type = 'button';
   content.onclick = () => show(entry.view);
  }
  timestamp.dateTime = entry.date.toISOString();
  timestamp.textContent = time(entry.date);
  row.append(content,timestamp);
  return row;
 }

 function renderFeed() {
  for (const [i,list] of feedLists.entries()) {
   list.replaceChildren(...events.slice(0,i === 0 ? 40 : 9).map(eventRow));
   if (!events.length) empty(list,'Session events will appear here.');
  }
 }

 function emit(label, kind, view) {
  events.unshift({label,kind,view,date:new Date()});
  events = events.slice(0,40);
  if (!paused) renderFeed();
 }

 function toggleFeed() {
  paused = !paused;
  $('pauseFeed').setAttribute('aria-pressed',String(paused));
  $('pauseFeed').textContent = paused ? 'Resume' : 'Pause';
  if (!paused) renderFeed();
 }

 function reset() {
  events = [];
  paused = false;
  projectRequest++;
  $('refreshProjects').disabled = false;
  $('projectEvents').replaceChildren();
  $('projectStatus').textContent = 'GitHub events can be delayed.';
  $('pauseFeed').setAttribute('aria-pressed','false');
  $('pauseFeed').textContent = 'Pause';
  renderFeed();
  show('chat',false);
  setCollapsed('nav',false);
  setCollapsed('monitor',true);
  $('advancedNav').open=false;
  $('brainGraphDisclosure').open=false;
  document.dispatchEvent(new Event('nexus:reset'));
  inspectorOpener=null;
 }

 function repoEntry(repo, event) {
  const labels = {
   PushEvent:'branch updated', PullRequestEvent:'pull request activity', IssuesEvent:'issue activity',
   IssueCommentEvent:'issue comment', CreateEvent:'branch or tag created', ReleaseEvent:'release activity'
  };
  const date = new Date(event.created_at), title = labels[event.type];
  if (!title || !Number.isFinite(date.getTime())) return null;
  const url = 'https://github.com/SouthPaw302/' + repo;
  const number = event.payload?.pull_request?.number ?? event.payload?.issue?.number;
  const area = event.type === 'PullRequestEvent' ? '/pull/' : '/issues/';
  return { label:repo + ' · ' + title, kind:'research', date, url:url+(Number.isSafeInteger(number)&&number>0?area+number:'/activity') };
 }

 async function refreshProjects() {
  const button = $('refreshProjects'), label = $('projectStatus'), request = ++projectRequest;
  button.disabled = true;
  label.textContent = 'Checking public GitHub events…';
  const results = await Promise.allSettled(repositories.map(async repo => {
   const response = await fetch('https://api.github.com/repos/SouthPaw302/'+repo+'/events?per_page=8', {
    credentials:'omit', referrerPolicy:'no-referrer', signal:AbortSignal.timeout(10000)
   });
   if (!response.ok) throw Error('GitHub returned ' + response.status);
   const rows = await response.json();
   if (!Array.isArray(rows)) throw Error('Invalid GitHub response');
   return rows.map(row => repoEntry(repo,row)).filter(Boolean);
  }));
  if (request !== projectRequest) return;
  const available = results.filter(result => result.status === 'fulfilled');
  if (available.length) {
   const list = $('projectEvents');
   const entries = available.flatMap(x=>x.value).sort((a,b)=>b.date-a.date).slice(0,18);
   list.replaceChildren(...entries.map(eventRow));
   if (!entries.length) empty(list,'No recent public activity in the linked repositories.');
   label.textContent = 'Checked at ' + time(new Date()) + (available.length < repositories.length ? ' · Some repos unavailable' : ' · GitHub events can be delayed');
  } else {
   label.textContent = 'Public GitHub events are unavailable. Use the project links to open GitHub.';
  }
  button.disabled = false;
 }

 for (const control of navigation) control.onclick = () => {
  show(control.dataset.viewTarget);

 };
 $('toggleNav').onclick = () => setCollapsed('nav',!$('navigationContent').hidden);
 $('toggleMonitor').onclick = () => {
  if ($('monitorContent').hidden) setCollapsed('monitor',false);
  else closeInspector(true);
 };
 $('openInspector').onclick = () => {
  if (!$('monitorContent').hidden) {closeInspector(true);return;}
  inspectorOpener=$('openInspector');
  setCollapsed('monitor',false);
  $('cabin').classList.add('inspector-drawer');
  $('toggleMonitor').focus();
 };
 $('pauseFeed').onclick = toggleFeed;
 $('refreshProjects').onclick = refreshProjects;
 document.addEventListener('keydown',event=>{
  if (event.key==='Escape'&&$('cabin').classList.contains('inspector-drawer')) closeInspector(true);
 });
 mobile.addEventListener('change',()=>{closeInspector();setCollapsed('monitor',true);});
 $('openContext').onclick = () => {
  show('chat');
  $('contextDetails').open = true;
  $('context').focus();
 };
 window.meshCabin = {
  show, emit, reset, statusText,
  revealInspector() {
   if (!mobile.matches) setCollapsed('monitor',false);
  },
  connected(value) {
   $('state').closest('.connection').classList.toggle('connected',value);
   statusText('connectionState',value?'GitHub workflow ready':'Locked');
   $('ownerAccountState').textContent=value?'Owner session connected · GitHub workflow reachable':'Locked';
  }
 };
 reset();
})();
