'use strict';

(() => {
 const $ = id => document.getElementById(id);
 const canvas = $('brainGraphCanvas'), ctx = canvas.getContext('2d');
 const viewport = $('graphViewport'), filter = $('brainFilter'), kindFilter = $('brainKind');
 const style = {
  model: {color:'#5de4ff', anchor:[0,0,0]},
  architecture: {color:'#c694ff', anchor:[-.51,-.20,.16]},
  procedure: {color:'#61fcc0', anchor:[.53,-.19,.10]},
  'wiki-page': {color:'#ffcd72', anchor:[0,.46,-.24]},
  other: {color:'#ffd085', anchor:[.21,.48,.14]}
 };
 const buttons = [...document.querySelectorAll('[data-graph-view]')];
 const pointers = new Map();
 let graph = null, positions = new Map(), timeline = [], selected = null, points = [];
 let mode = '3d', zoom = 1, yaw = .27, pitch = -.12, offset = [0,0];
 let pan = false, focused = false, expanded = false, moved = false;

 function resetCamera() {
  zoom = 1;
  yaw = .27;
  pitch = -.12;
  offset = [0,0];
 }

 function makeLayout(nodes) {
  const groups = new Map();
  for (const node of nodes) {
   const type = Object.hasOwn(style,node.kind) ? node.kind : 'other';
   if (!groups.has(type)) groups.set(type,[]);
   groups.get(type).push(node);
  }
  const result = new Map();
  for (const [type, group] of groups) {
   const config = style[type];
   for (const [index,node] of group.entries()) {
    const theta = index * 2.399963, spread = .34 * Math.sqrt((index+.2)/group.length);
    const [x,y,z] = config.anchor;
    result.set(node.id,{
     x:x+Math.cos(theta)*spread, y:y+Math.sin(theta)*spread,
     z:z+Math.sin((index+1)*1.73)*.24, color:config.color
    });
   }
  }
  return result;
 }

 function related(id) {
  return graph?.edges.filter(edge => edge.a === id || edge.b === id) ?? [];
 }

 function visibleNodes() {
  const query = filter.value.trim().toLowerCase(), kind = kindFilter.value;
  const neighborhood = focused && selected
   ? new Set([selected,...related(selected).map(edge=>edge.a===selected?edge.b:edge.a)]) : null;
  return graph?.nodes.filter(node =>
   (!kind || node.kind === kind) && (!query || (node.title+' '+node.kind).toLowerCase().includes(query)) &&
   (!neighborhood || neighborhood.has(node.id))) ?? [];
 }

 function project(node, width, height, center) {
  const {color,x,y,z} = positions.get(node.id);
  const dx=x-center.x, dy=y-center.y, dz=z-center.z;
  let px=dx, py=dy, depth=0;
  if (mode === '3d') {
   px=dx*Math.cos(yaw)+dz*Math.sin(yaw);
   const rotatedZ=-dx*Math.sin(yaw)+dz*Math.cos(yaw);
   py=dy*Math.cos(pitch)-rotatedZ*Math.sin(pitch);
   depth=dy*Math.sin(pitch)+rotatedZ*Math.cos(pitch);
  }
  const perspective=1/(1-depth*.42), scale=Math.min(width,height*1.55)*.48*zoom;
  return {...node,color,depth,x:width/2+offset[0]+px*scale*perspective,y:height/2+offset[1]+py*scale*perspective,r:Math.max(4,(node.id===selected?10:6)*perspective)};
 }

 function renderEdges(map) {
  for (const edge of graph.edges) {
   const a=map.get(edge.a), b=map.get(edge.b);
   if (!a || !b) continue;
   const highlighted=a.id===selected||b.id===selected;
   ctx.beginPath();
   ctx.lineWidth=highlighted?1.8:.75;
   ctx.strokeStyle=highlighted?'#78e3ffc9':selected?'#7597bf45':'#89aec881';
   ctx.moveTo(a.x,a.y);
   ctx.lineTo(b.x,b.y);
   ctx.stroke();
  }
 }

 function renderClusters() {
  const byColor=new Map();
  for (const node of points) {
   if (!byColor.has(node.color)) byColor.set(node.color,[]);
   byColor.get(node.color).push(node);
  }
  for (const [color,nodes] of byColor) {
   if (nodes.length<2) continue;
   const xs=nodes.map(node=>node.x),ys=nodes.map(node=>node.y);
   const left=Math.min(...xs),right=Math.max(...xs),top=Math.min(...ys),bottom=Math.max(...ys);
   const x=(left+right)/2,y=(top+bottom)/2;
   ctx.save();
   ctx.translate(x,y);
   ctx.scale((right-left)/2+34,(bottom-top)/2+34);
   const glow=ctx.createRadialGradient(0,0,.08,0,0,1);
   glow.addColorStop(0,color+'28');
   glow.addColorStop(.68,color+'13');
   glow.addColorStop(1,color+'00');
   ctx.fillStyle=glow;
   ctx.fillRect(-1,-1,2,2);
   ctx.restore();
  }
 }

 function renderNode(node) {
  const active=node.id===selected;
  const light=ctx.createRadialGradient(node.x-node.r*.28,node.y-node.r*.3,0,node.x,node.y,node.r);
  light.addColorStop(0,'#f3fbff');
  light.addColorStop(.28,node.color);
  light.addColorStop(1,node.color+'55');
  ctx.shadowColor=node.color;
  ctx.shadowBlur=active?23:10;
  ctx.fillStyle=light;
  ctx.beginPath();
  ctx.arc(node.x,node.y,node.r,0,Math.PI*2);
  ctx.fill();
  ctx.shadowBlur=0;
  if (active) {
   ctx.beginPath();
   ctx.arc(node.x,node.y,node.r+5,0,Math.PI*2);
   ctx.strokeStyle=node.color;
   ctx.lineWidth=1.2;
   ctx.stroke();
  }
 }

 function renderLabels(width, height) {
  const adjacent=new Set(related(selected).map(edge=>edge.a===selected?edge.b:edge.a));
  const candidates=points.filter(node=>node.id===selected || (selected?adjacent.has(node.id):points.length<=14||filter.value.trim()));
  const labels=[];
  for (const node of candidates.sort((a,b)=>Number(b.id===selected)-Number(a.id===selected)||b.depth-a.depth)) {
   const active=node.id===selected;
   const text=node.title.length>43?node.title.slice(0,42)+'…':node.title;
   ctx.font=active?'650 13px system-ui':'500 12px system-ui';
   const w=ctx.measureText(text).width+12, h=20;
   const x=node.x+w+17>width?node.x-w-node.r-8:node.x+node.r+7, y=node.y-10;
   if ((x<0||y<0||y+h>height||x+w>width) || (!active&&labels.some(l=>x<l.x+l.w&&x+w>l.x&&y<l.y+l.h&&y+h>l.y))) continue;
   ctx.fillStyle=active?'#11354a':'#0b192bdc';
   ctx.fillRect(x,y,w,h);
   if (active) {ctx.strokeStyle=node.color;ctx.strokeRect(x+.5,y+.5,w-1,h-1);}
   ctx.fillStyle='#e9f5ff';
   ctx.fillText(text,x+6,y+14);
   labels.push({x,y,w,h});
  }
 }

 function draw() {
  if (!ctx || viewport.hidden) return;
  const box=canvas.getBoundingClientRect();
  if (!box.width || !box.height) return;
  const dpr=Math.min(window.devicePixelRatio||1,2);
  const width=Math.round(box.width),height=Math.round(box.height);
  if (canvas.width!==Math.round(width*dpr)) canvas.width=Math.round(width*dpr);
  if (canvas.height!==Math.round(height*dpr)) canvas.height=Math.round(height*dpr);
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,width,height);
  points=[];
  if (!graph) return;
  const center=focused&&selected?positions.get(selected):{x:0,y:0,z:0};
  points=visibleNodes().map(node=>project(node,width,height,center)).sort((a,b)=>a.depth-b.depth);
  renderClusters();
  renderEdges(new Map(points.map(node=>[node.id,node])));
  for (const node of points) renderNode(node);
  renderLabels(width,height);
 }

 function listMessage(list, text) {
  const item=document.createElement('li');
  item.textContent=text;
  list.append(item);
 }

 function renderLibrary(nodes) {
  const list=$('graphLibrary');
  list.replaceChildren();
  for (const node of nodes) {
   const item=document.createElement('li'), button=document.createElement('button'), caption=document.createElement('small');
   button.type='button';
   button.textContent=node.title;
   const count=related(node.id).length;
   caption.textContent=node.kind+' · '+count+(count===1?' connection':' connections');
   button.append(caption);
   button.setAttribute('aria-pressed',String(node.id===selected));
   button.onclick=()=>{
    selectRecord(node.id);
    list.querySelector('button[aria-pressed="true"]')?.focus();
   };
   item.append(button);
   list.append(item);
  }
  if (!nodes.length) listMessage(list,graph?'No records match the filters.':'Load a graph snapshot first.');
 }

 function renderTimeline() {
  const list=$('graphTimeline');
  list.replaceChildren();
  for (const entry of timeline) {
   const item=document.createElement('li'), time=document.createElement('time'), caption=document.createElement('small');
   time.dateTime=entry.date.toISOString();
   time.textContent=new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'medium'}).format(entry.date);
   caption.textContent=entry.detail;
   item.append(time,caption);
   list.append(item);
  }
  if (!timeline.length) listMessage(list,'Snapshot changes appear after a graph is loaded.');
 }

 function renderView() {
  const nodes=visibleNodes();
  if (mode==='library') renderLibrary(nodes);
  else if (mode==='timeline') renderTimeline();
  else draw();
  $('graphEmpty').hidden=nodes.length>0;
  $('graphEmpty').textContent=graph?'No records match the filters.':'Load a Second Brain snapshot to explore its records.';
  if (graph) $('brainGraphStatus').textContent=nodes.length+' of '+graph.nodes.length+' records · '+graph.edges.length+' relationships · '+graph.coverage;
 }

 function renderInspector() {
  const title=$('graphRecordTitle'), detail=$('brainGraphDetail'), list=$('graphConnections');
  const node=graph?.byId.get(selected);
  list.replaceChildren();
  $('graphActions').hidden=!node;
  title.textContent=node?.title??'No record selected';
  detail.textContent=node ? node.kind+' · '+related(node.id).length+' connections in this snapshot' : 'Select a node or library item to inspect it.';
  if (!node) return;
  for (const edge of related(node.id)) {
   const other=graph.byId.get(edge.a===node.id?edge.b:edge.a);
   const item=document.createElement('li'), button=document.createElement('button'), label=document.createElement('span');
   button.type='button';
   button.textContent=other.title;
   label.className='connection-detail';
   label.textContent=edge.relation+(edge.a===node.id?' →':' ←');
   button.append(label);
   button.onclick=()=>{
    filter.value='';
    kindFilter.value='';
    selectRecord(other.id);
   };
   item.append(button);
   list.append(item);
  }
 }

 function selectRecord(id) {
  if (!graph?.byId.has(id)) return;
  selected=id;
  if (focused) resetCamera();
  renderInspector();
  renderView();
  window.meshCabin?.revealInspector();
 }

 function rememberSnapshot(previous, next) {
  const nodes=next.nodes.length, edges=next.edges.length;
  let detail=nodes+' records · '+edges+' relationships';
  if (previous) {
   const before=new Map(previous.nodes.map(node=>[node.id,node.title+'|'+node.kind]));
   const after=new Set(next.nodes.map(node=>node.id));
   const added=next.nodes.filter(node=>!before.has(node.id)).length;
   const changed=next.nodes.filter(node=>before.has(node.id)&&before.get(node.id)!==node.title+'|'+node.kind).length;
   const removed=previous.nodes.filter(node=>!after.has(node.id)).length;
   const key=edge=>JSON.stringify([edge.a,edge.b,edge.relation]);
   const oldEdges=new Set(previous.edges.map(key)), newEdges=new Set(next.edges.map(key));
   const linkChanges=[...oldEdges].filter(edge=>!newEdges.has(edge)).length+[...newEdges].filter(edge=>!oldEdges.has(edge)).length;
   detail+=' · '+added+' added, '+changed+' changed, '+removed+' removed · '+linkChanges+' relationship changes';
  } else detail+=' · First loaded snapshot';
  timeline.unshift({date:new Date(),detail});
  timeline=timeline.slice(0,14);
 }

 function load(value) {
  if (!Array.isArray(value?.nodes)||!Array.isArray(value?.edges)||value.nodes.length>100||value.edges.length>10000) return false;
  const byId=new Map();
  for (const node of value.nodes) {
   if (typeof node?.id==='string'&&typeof node.title==='string'&&typeof node.kind==='string') byId.set(node.id,node);
  }
  const edges=value.edges.filter(edge=>byId.has(edge?.a)&&byId.has(edge?.b)&&typeof edge.relation==='string');
  const next={nodes:[...byId.values()],byId,edges,coverage:typeof value.coverage==='string'?value.coverage:'Second Brain snapshot'};
  rememberSnapshot(graph,next);
  graph=next;
  positions=makeLayout(graph.nodes);
  if (!byId.has(selected)) {
   selected=null;
   focused=false;
   $('graphFocus').setAttribute('aria-pressed','false');
   resetCamera();
  }
  $('brainGraphLoad').textContent='Refresh graph';
  window.meshCabin?.statusText('brainState',graph.nodes.length+' records loaded');
  renderInspector();
  renderView();
  return true;
 }

 function setView(nextMode) {
  mode=nextMode;
  const isMap=mode==='2d'||mode==='3d';
  viewport.hidden=!isMap;
  $('graphLibrary').hidden=mode!=='library';
  $('graphTimeline').hidden=mode!=='timeline';
  for (const button of buttons) button.setAttribute('aria-pressed',String(button.dataset.graphView===mode));
  renderView();
 }

 function setExpanded(value) {
  expanded=value;
  viewport.classList.toggle('expanded',value);
  $('graphExpand').setAttribute('aria-pressed',String(value));
  draw();
 }

 function setZoom(factor) {
  zoom=Math.min(4,Math.max(.42,zoom*factor));
  draw();
 }

 function move(dx,dy) {
  if (pan||mode==='2d') {
   offset[0]+=dx;
   offset[1]+=dy;
  } else {
   yaw+=dx*.008;
   pitch=Math.max(-1.4,Math.min(1.4,pitch+dy*.008));
  }
  draw();
 }

 function pinchDistance() {
  const [a,b]=pointers.values();
  return b?Math.hypot(a.x-b.x,a.y-b.y):0;
 }

 for (const button of buttons) button.onclick=()=>setView(button.dataset.graphView);
 filter.oninput=kindFilter.onchange=renderView;
 $('brainGraphReset').onclick=()=>{resetCamera();draw();};
 $('graphZoomIn').onclick=()=>setZoom(1.25);
 $('graphZoomOut').onclick=()=>setZoom(.8);
 $('graphPan').onclick=()=>{
  pan=!pan;
  $('graphPan').setAttribute('aria-pressed',String(pan));
 };
 $('graphFocus').onclick=()=>{
  if (!selected) {
   $('brainGraphStatus').textContent='Select a record to focus on its neighborhood.';
   return;
  }
  focused=!focused;
  $('graphFocus').setAttribute('aria-pressed',String(focused));
  resetCamera();
  renderView();
 };
 $('graphExpand').onclick=()=>setExpanded(!expanded);
 $('graphAsk').onclick=()=>window.meshCabinAsk?.(graph?.byId.get(selected));
 $('graphSources').onclick=()=>window.meshCabinSources?.(graph?.byId.get(selected));
 canvas.onpointerdown=event=>{
  if (!pointers.size) moved=false;
  pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  if (pointers.size>1) moved=true;
  canvas.setPointerCapture(event.pointerId);
 };
 canvas.onpointermove=event=>{
  const prior=pointers.get(event.pointerId);
  if (!prior) return;
  const previousDistance=pinchDistance(),dx=event.clientX-prior.x,dy=event.clientY-prior.y;
  if (!moved && Math.abs(dx)+Math.abs(dy)<4) return;
  moved=true;
  pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  if (previousDistance>0) setZoom(pinchDistance()/previousDistance);
  else move(dx,dy);
 };
 canvas.onpointerup=event=>{
  pointers.delete(event.pointerId);
  if (moved) return;
  const box=canvas.getBoundingClientRect(),x=event.clientX-box.left,y=event.clientY-box.top;
  const node=points.findLast(p=>Math.hypot(x-p.x,y-p.y)<p.r+9);
  if (node) selectRecord(node.id);
 };
 canvas.onpointercancel=canvas.onlostpointercapture=event=>pointers.delete(event.pointerId);
 canvas.onwheel=event=>{
  if (!graph) return;
  event.preventDefault();
  setZoom(Math.exp(-event.deltaY*.001));
 };
 canvas.onkeydown=event=>{
  const arrows={ArrowLeft:[-22,0],ArrowRight:[22,0],ArrowUp:[0,-22],ArrowDown:[0,22]};
  if (arrows[event.key]) move(...arrows[event.key]);
  else if (event.key==='+'||event.key==='=') setZoom(1.25);
  else if (event.key==='-') setZoom(.8);
  else if (event.key==='Home') {resetCamera();draw();}
  else return;
  event.preventDefault();
 };
 document.addEventListener('keydown',event=>{
  if (event.key==='Escape'&&expanded) setExpanded(false);
 });
 if (typeof ResizeObserver==='function') new ResizeObserver(draw).observe(viewport);

 window.meshGraph={
  load,draw,
  clear() {
   graph=null;positions=new Map();timeline=[];selected=null;focused=false;pan=false;
   filter.value='';kindFilter.value='';
   $('graphFocus').setAttribute('aria-pressed','false');
   $('graphPan').setAttribute('aria-pressed','false');
   $('brainGraphLoad').textContent='Load graph';
   $('brainGraphStatus').textContent='No graph loaded.';
   window.meshCabin?.statusText('brainState','Graph not loaded');
   resetCamera();setExpanded(false);setView(window.matchMedia('(max-width: 540px)').matches?'library':'3d');renderInspector();
  }
 };
 if (window.matchMedia('(max-width: 540px)').matches) setView('library');
})();
