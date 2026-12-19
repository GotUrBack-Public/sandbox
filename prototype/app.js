'use strict';
const $=s=>document.querySelector(s), main=$('main'), modal=$('dialog');
const nav={dashboard:'LayoutDashboard',library:'LibraryBig',upload:'CloudUpload',collections:'FolderClosed',search:'Search',settings:'Settings'};
const label=k=>k[0].toUpperCase()+k.slice(1);
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
const icon=(k,n=20)=>`<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round">${shapes[k]}</svg>`;
const bytes=n=>n<1024?n+' B':n<1048576?+(n/1024).toFixed(1)+' KB':+(n/1048576).toFixed(1)+' MB';
const sum=a=>a.reduce((t,d)=>t+d.blob.size,0);
const date=t=>new Intl.DateTimeFormat(state.profile.format==='iso'?'sv-SE':'en-US',state.profile.format==='iso'?{}:{dateStyle:'medium'}).format(t);
const item=id=>state.items.find(d=>d.id===id);
const folder=id=>state.folders.find(c=>c.id===id)?.name||'Unfiled';
const tags=t=>t.map(x=>`<span class="tag">${esc(x)}</span>`).join('');
const parseTags=v=>[...new Set(v.split(',').map(x=>x.trim()).filter(Boolean))];
const size=()=>sum(state.items), viewer=()=>state.profile.role==='Viewer';
const newId=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,8);
const btn=(act,text,ic='',cls='',extra='')=>`<button type="button" data-act="${act}" class="${cls}" ${extra}>${ic?icon(ic,18):''}${esc(text)}</button>`;
const ib=(act,text,ic,cls='',extra='')=>btn(act,'',ic,'ib '+cls,`aria-label="${esc(text)}" title="${esc(text)}" ${extra}`);
const field=(title,key,value='',placeholder='',attrs='')=>`<label>${title}<input name="${key}" value="${esc(value)}" placeholder="${esc(placeholder)}" ${attrs}></label>`;
const select=(title,key,choices,value)=>`<label>${key==='sort'?'':title}<span class="select"><select name="${key}" aria-label="${title}">${choices.map(([id,name])=>`<option value="${esc(id)}" ${value===id?'selected':''}>${esc(name)}</option>`).join('')}</select>${icon('ChevronDown',16)}</span></label>`;
const groups=(all='Unfiled')=>[['',all],...state.folders.map(c=>[c.id,c.name])];
const head=(name,cta='')=>`<header class="head"><h1>${esc(name)}</h1>${cta}</header>`;
const uploadBtn=()=>btn('upload','Upload files','Upload','primary',viewer()?'disabled':'');
const empty=(title,message,actions='')=>`<section class="panel empty"><h2>${title}</h2><p>${message}</p>${actions}</section>`;
let state,db,current='',back='library',activeId='',view,query='',starred=false,page=1,filters={},sort='recent',tab='Profile',timer,previewURL;
let queue=[],uploadCol='',uploadTags='',busy=false,dialogKind,dialogId;
function toast(t){
  clearTimeout(timer);const el=$('#notice');el.textContent=t;el.hidden=false;timer=setTimeout(()=>el.hidden=true,3100);
}
async function save(message){
  if(db)try{await transact(db,state)}catch{db=null;draw();toast('Storage is full. Changes will only last for this session.');return}
  if(message)toast(message);
}
function record(d,what){
  state.activity.unshift({what,name:d.name,at:Date.now(),id:d.id});state.activity.length=Math.min(state.activity.length,50);
}
function shell(){
  const p=state.profile;
  const brand=`<a class="brand" href="#library"><img alt="" src="assets/book.svg"><span>Data Management Library</span></a>`;
  $('#mobile').innerHTML=ib('menu','Open navigation','Menu')+brand+ib('search','Search','Search');
  $('#rail').innerHTML=`<div class="between">${brand}${ib('close','Close navigation','X','mobile-only')}</div>
  <nav aria-label="Main navigation">${Object.entries(nav).map(([k,ic])=>`<a href="#${k}" ${(current==='detail'?'library':current)===k?'aria-current="page"':''}>${icon(ic,21)}${label(k)}</a>`).join('')}</nav>
  <section class="storage"><b>${icon('Cloud')}Storage</b><progress aria-label="Storage used" max="${capacity}" value="${size()}"></progress>${bytes(size())} of 50 MB used</section>
  <button data-act="profile" class="identity"><b class="avatar">${esc(p.name.split(/\s+/).slice(0,2).map(w=>w[0]).join('').toUpperCase())}</b><span><strong>${esc(p.name)}</strong><small>${p.role}</small></span>${icon('ChevronsUpDown',17)}</button>`;
  document.body.classList.toggle('reduced',p.reduce);
  drawer(false);
}
function drawer(open){
  $('#shade').hidden=!open;main.inert=open;$('#mobile').inert=open;
  $('#rail').inert=!open&&matchMedia('(max-width:800px)').matches;
  document.body.classList.toggle('drawer',open);
  $('[data-act="menu"]').setAttribute('aria-expanded',String(open));
  if(open)$('[data-act="close"]').focus();
}
function go(hash){
  if(location.hash==='#'+hash)route(true);else location.hash=hash;
}
function route(reset=false){
  if(!state)return;
  if(modal.open)modal.close();
  const [section,id]=location.hash.slice(1).split('/');
  const target=section==='detail'&&item(id)?'detail':Object.hasOwn(nav,section)?section:state.profile.start;
  if(target==='detail'&&current!=='detail')back=current||'library';
  if(['library','search'].includes(target)&&(reset||current!=='detail'||id||target!==back)){
    query='';starred=false;page=1;sort='recent';filters=state.folders.some(c=>c.id===id)?{col:id}:{};
  }
  if(target==='settings')tab=id==='permissions'?'Permissions':'Profile';
  current=target;activeId=id||'';draw();window.scrollTo(0,0);
  (current==='search'?$('#query'):main).focus({preventScroll:true});
}
function draw(){
  if(previewURL)URL.revokeObjectURL(previewURL);
  shell();
  document.title=(current==='detail'?item(activeId).name:label(current))+' · Data Management Library';
  const content={library:library,search:library,dashboard,detail,collections,upload,settings}[current]();
  main.innerHTML=`<div class="page">${db?'':'<p class="warning" role="alert">Browser storage is unavailable. Changes will only last for this session.</p>'}${content}</div>`;
  if($('#results'))results();
  if(current==='detail')preview(item(activeId));
  if($('#queue'))showQueue();
}
function art(d){
  return d.art===undefined?`<span class="blank">${icon('FileText',35)}${esc(d.type)}</span>`:`<img alt="" src="assets/${d.art}.webp">`;
}
const star=d=>ib('star',(d.star?'Unstar ':'Star ')+d.name,'Star','star',`aria-pressed="${d.star}"`);
const more=d=>ib('actions','More actions for '+d.name,'Ellipsis');
const typeIcon=d=>icon(d.type==='JSON'?'FileJson':/CSV|TSV/.test(d.type)?'FileSpreadsheet':'FileText',16);
function card(d){
  return `<article class="dataset" data-id="${d.id}"><div class="cover">${art(d)}${star(d)}</div>
  <div class="cardtext"><div class="between"><h2>${btn('detail',d.name,'','stretch')}</h2>${more(d)}</div>
  <div class="meta"><b>${typeIcon(d)}${esc(d.type)}</b><i></i>${bytes(d.blob.size)}<i></i>${date(d.date)}</div>
  <div class="tags">${tags(d.tags.slice(0,3))}${d.tags.length>3?' +'+(d.tags.length-3):''}</div></div></article>`;
}
function list(items){
  return `<div class="tablebox"><table class="list"><thead><tr><th>Name</th><th>Type</th><th>Size</th><th>Uploaded</th><th>Tags</th><th>Actions</th></tr></thead><tbody>${items.map(d=>`<tr data-id="${d.id}"><td><button data-act="detail"><span class="mini">${art(d)}</span><span>${esc(d.name)}<small class="compact">${esc(d.type)} · ${bytes(d.blob.size)} · ${date(d.date)}</small></span></button></td><td>${esc(d.type)}</td><td>${bytes(d.blob.size)}</td><td>${date(d.date)}</td><td><div class="tags">${tags(d.tags.slice(0,2))}</div></td><td><div class="actions">${star(d)}${more(d)}</div></td></tr>`).join('')}</tbody></table></div>`;
}
function library(){
  const lib=current==='library';
  return head(label(current),lib?uploadBtn():'')+(lib?`<div class="tabs"><button data-act="all" aria-pressed="${!starred}">All datasets <span class="count">${state.items.length}</span></button>${btn('starred','Starred','Star','',`aria-pressed="${starred}"`)}</div>`:'')+`
  <div class="tools"><div class="searchbox">${icon('Search')}<input type="search" id="query" aria-label="Search datasets, files, and tags" placeholder="${lib?'Search datasets…':'Search by name, tag, file type or collection…'}" value="${esc(query)}"><kbd>/</kbd></div>
  ${btn('filters','Filters','SlidersHorizontal','secondary')}
  ${select('Sort datasets','sort',[['recent','Newest first'],['old','Oldest first'],['az','Name A–Z'],['large','Largest first'],['small','Smallest first']],sort)}
  <div class="views">${['grid','list'].map(k=>ib(k,label(k)+' view',k==='grid'?'LayoutGrid':'List','',`aria-pressed="${k===view}"`)).join('')}</div></div><div id="results"></div>`;
}
function results(){
  const term=query.trim().toLowerCase(), f=filters;
  const a=state.items.filter(d=>(!starred||d.star)&&(!f.type||d.type===f.type)&&(!f.col||d.col===f.col)&&(!f.tag||d.tags.includes(f.tag))&&(!f.days||d.date>=Date.now()-Number(f.days)*day)&&
    [d.name,d.file,d.type,d.desc,folder(d.col),...d.tags].some(v=>v.toLowerCase().includes(term)));
  a.sort((x,y)=>({recent:y.date-x.date,old:x.date-y.date,az:x.name.localeCompare(y.name),small:x.blob.size-y.blob.size,large:y.blob.size-x.blob.size}[sort]));
  const picked=Object.entries(f).filter(([,v])=>v);
  const count=a.length, pages=Math.ceil(count/6);page=Math.min(pages||1,page);
  const shown=a.slice((page-1)*6,page*6);
  let html=picked.length?`<div class="chips">${picked.map(([key,value])=>btn('remove',key==='col'?folder(value):key==='days'?'Last '+value+' days':value,'X','tag',`data-key="${key}"`)).join('')}${btn('clear','Clear filters')}</div>`:'';
  if(current==='search'){
    if(!term&&state.recent.length)html+=`<div class="chips">Recent searches ${state.recent.map((v,i)=>btn('recall',v,'Clock3','tag',`data-index="${i}"`)).join('')}${btn('forget','Clear')}</div>`;
    html+=`<h2 class="result-count">${count} result${count===1?'':'s'}</h2>`;
  }
  html+=`<span class="sr" role="status">${count} dataset${count===1?'':'s'}</span>`;
  if(!count)html+=(term||picked.length)?empty('No matching datasets','Try a different keyword or remove a filter.',btn('reset','Clear search and filters','','secondary')):starred?empty('No starred datasets','Use the star on a dataset to keep it here.',btn('all','Browse all datasets')):empty('Your library is empty','Add your first file to get started.',uploadBtn());
  else html+=view==='grid'?`<div class="cards">${shown.map(card).join('')}</div>`:list(shown);
  if(pages>1)html+=`<div class="between pager">Showing ${(page-1)*6+1}–${(page-1)*6+shown.length} of ${count}<div class="actions">${ib('previous','Previous page','ChevronLeft','',page===1?'disabled':'')}${Array.from({length:pages},(_,i)=>i+1).filter(i=>Math.abs(i-page)<3).map(i=>btn('page',i,'','',`data-index="${i}" ${page===i?'aria-current="page"':''}`)).join('')}${ib('next','Next page','ChevronRight','',page===pages?'disabled':'')}</div></div>`;
  $('#results').innerHTML=html;
}
function remember(){
  const s=query.trim();if(s){state.recent=[s,...state.recent.filter(v=>v!==s)].slice(0,4);save()}
}


function dashboard(){
  const stats=[['Database','Total datasets',state.items.length,state.folders.length+' collections'],['CloudUpload','Recent uploads',state.items.filter(d=>Date.now()-d.date<day*7).length,'Last 7 days'],['HardDrive','Storage used',bytes(size()),'of 50 MB']];
  return head('Dashboard',uploadBtn())+`<div class="stats">${stats.map(([ic,t,n,txt])=>`<section class="panel"><b>${icon(ic)}${t}</b><p><strong>${n}</strong> ${txt}</p></section>`).join('')}</div>
  <div class="between section"><h2>Recently uploaded</h2>${btn('library','View library')}</div>
  ${state.items.length?`<div class="cards recent">${state.items.slice(0,3).map(card).join('')}</div>`:empty('No uploads yet','Your most recent files will appear here.')}
  <section class="panel section"><h2>Recent activity</h2>${state.activity.slice(0,8).map(a=>`<div class="row" data-id="${a.id}">${icon('Clock3',17)}<span>${esc(a.what)} ${item(a.id)?btn('detail',a.name):esc(a.name)}</span><time>${date(a.at)}</time></div>`).join('')||'<p>No activity yet.</p>'}</section>`;
}
function collections(){
  return head('Collections',btn('new','New collection','FolderPlus','primary',viewer()?'disabled':''))+`<div class="cards">${state.folders.map(c=>{
    const a=state.items.filter(d=>d.col===c.id);
    return `<section class="panel folder" data-id="${c.id}"><div class="between">${icon('FolderClosed',52)}${ib('manage','Manage '+c.name,'Ellipsis','',viewer()?'disabled':'')}</div><h2>${btn('folder',c.name,'','stretch')}</h2><p>${a.length} dataset${a.length===1?'':'s'} · ${bytes(sum(a))}</p></section>`
  }).join('')}</div>${state.folders.length?'':empty('No collections yet','Create a collection to group related files.')}
  <h2 class="section">Unfiled datasets</h2>${state.items.some(d=>!d.col)?list(state.items.filter(d=>!d.col)):'<p>All datasets are organized into collections.</p>'}`;
}
function detail(){
  const d=item(activeId), disabled=viewer()?'disabled':'';
  return `<div data-id="${d.id}">${btn('back',label(back),'ChevronLeft','crumb')}<header class="head detail"><div class="actions"><h1>${esc(d.name)}</h1>${star(d)}</div><div class="actions">${ib('delete','Delete dataset','Trash2','secondary red',disabled)}${btn('edit','Edit','Pencil','secondary',disabled)}${btn('download','Download','Download','primary')}</div></header>
  <div class="columns"><section class="panel preview"><div class="between"><h2>Preview</h2><b>${typeIcon(d)}${esc(d.type)}</b></div><div id="preview" role="region" aria-label="File preview" tabindex="0"><p class="loading" role="status">Loading preview…</p></div></section>
  <section class="panel"><h2>Metadata</h2><p>${esc(d.desc||'No description yet.')}</p><dl>${[['File name',esc(d.file)],['Size',bytes(d.blob.size)],['Uploaded',date(d.date)],['Collection',d.col?`<a href="#library/${d.col}">${esc(folder(d.col))}</a>`:'Unfiled'],['Tags',tags(d.tags)||'None']].map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl></section></div>
  <section class="panel section"><h2>Version history</h2>${d.versions.map((v,i)=>`<div class="row"><span><b>Version ${d.versions.length-i} ${!i?tags(['Current']):''}</b><small>${esc(v.note)}</small></span><time>${date(v.at)}</time>${i?btn('restore','Restore','','',`data-index="${i}" ${disabled}`):''}</div>`).join('')}</section></div>`;
}
function delimited(text,sep){
  const rows=[];let row=[],value='',quoted=false;
  for(let i=0;i<text.length&&rows.length<21;i++){
    const c=text[i];
    if(c==='"'){
      if(quoted&&text[i+1]==='"'){value+='"';i++}else quoted=!quoted;
    }else if(!quoted&&(c===sep||c==='\n')){
      row.push(value);value='';
      if(c==='\n'){rows.push(row);row=[]}
    }else if(c!=='\r')value+=c;
  }
  if(row.length||value)rows.push([...row,value]);
  return rows;
}
async function preview(d){
  const box=$('#preview');
  try{
    if(/^image\/(jpeg|png|webp|gif)$/.test(d.blob.type)){
      previewURL=URL.createObjectURL(d.blob);
      box.innerHTML=`<img src="${previewURL}" alt="Preview of ${esc(d.name)}">`;return;
    }
    if(!['CSV','TSV','TXT','JSON','MD'].includes(d.type)){
      box.innerHTML=empty('Preview unavailable','Download this file to view it in its own app.');return;
    }
    const str=await d.blob.slice(0, d.type==='JSON'?2500000:150000).text();
    if(!box.isConnected)return;
    let rows;
    if(['CSV','TSV'].includes(d.type))rows=delimited(str,d.type==='CSV'?',':'\t');
    if(d.type==='JSON'&&d.blob.size<=2500000){
      const records=JSON.parse(str);
      if(Array.isArray(records)&&records[0]&&typeof records[0]==='object'){
        const keys=Object.keys(records[0]).slice(0,30);
        rows=[keys,...records.slice(0,20).map(row=>keys.map(k=>row?.[k]))];
      }
    }
    if(!rows?.length){box.innerHTML=`<pre>${esc(str.slice(0,5000))}</pre>${str.length>5000?'<p>Showing the first 5,000 characters.</p>':''}`;return}
    const cells=(row,tag)=>row.slice(0,30).map(x=>`<${tag}>${esc(String(x??'').slice(0,300))}</${tag}>`).join('');
    box.innerHTML=`<div class="tablebox"><table><thead><tr>${cells(rows[0],'th')}</tr></thead><tbody>${rows.slice(1).map(row=>`<tr>${cells(row,'td')}</tr>`).join('')}</tbody></table></div><p>Showing ${rows.length-1} sample rows · ${Math.min(30,rows[0].length)} columns</p>`;
  }catch{box.innerHTML=empty('Could not read this preview','Check the file format or download the original file.')}
}
function upload(){
  if(viewer())return head('Upload')+empty('Viewing only','Switch to Owner in Settings to upload files.',btn('permissions','Manage permissions','','secondary'));
  return head('Upload')+`<div class="columns"><section class="panel"><div id="drop">${icon('CloudUpload',40)}<h2>Drag and drop files here</h2><p>Choose one or more files, up to 20 MB each.</p>${btn('browse','Choose files','Plus','secondary')}<input id="choose" type="file" hidden multiple></div>
  <div class="pair">${select('Collection','uploadCol',groups(),uploadCol)}${field('Tags','uploadTags',uploadTags,'Climate, weather','maxlength="120"')}</div><p class="hint">Files stay in this browser. Use sample data for this prototype.</p></section>
  <div class="panel" id="queue"></div></div>`;
}
function showQueue(){
  if(!$('#queue'))return;
  const done=queue.length&&queue.every(a=>a.progress===100);
  $('#queue').innerHTML=`<div class="between"><h2>Files (${queue.length})</h2>${queue.length&&!busy?btn('clearqueue','Clear all'):''}</div>
  ${queue.map((a,i)=>`<div class="row"><div class="grow"><b>${esc(a.file.name)}</b><small>${bytes(a.file.size)} · ${a.error?`<span class="red" role="alert">${a.error}</span>`:a.progress===100?'Uploaded':a.progress+'%'}</small>${!a.error?`<progress value="${a.progress}" aria-label="Progress for ${esc(a.file.name)}" max="100"></progress>`:''}</div>${a.progress===100?icon('CircleCheck'):ib('removefile','Remove '+a.file.name,'X','',`data-index="${i}" ${busy?'disabled':''}`)}</div>`).join('')||'<p>No files selected yet.</p>'}
  <div class="end">${done?btn('library','View library','LibraryBig','primary'):btn('send',busy?'Uploading…':'Upload files','Upload','primary',busy||!queue.some(a=>!a.error&&a.progress!==100)?'disabled':'')}</div>`;
  document.querySelectorAll('.columns input,.columns select,[data-act="browse"]').forEach(n=>n.disabled=busy);
}
function enqueue(files){
  if(busy||viewer())return;
  let total=size()+queue.reduce((s,a)=>s+(!a.error&&a.progress<100?a.file.size:0),0);
  for(const file of files){
    const error=!file.size?'This file is empty.':file.size>20*1024*1024?'Larger than 20 MB.':total+file.size>capacity?'Not enough space.':queue.some(a=>a.file.name===file.name&&a.file.size===file.size)?'Already selected.':'';
    if(!error)total+=file.size;
    queue.push({file,error,progress:0});
  }
  showQueue();
}
async function sendFiles(){
  if(busy||viewer())return;
  busy=true;showQueue();let count=0;
  const col=uploadCol,tags=parseTags(uploadTags);
  for(const a of queue.filter(a=>!a.error&&a.progress<100)){
    const file=a.file;
    try{
      await new Promise((resolve,reject)=>{
        const reader=new FileReader();
        reader.onprogress=ev=>{a.progress=Math.min(95,Math.round(100*ev.loaded/file.size));showQueue()};
        reader.onload=()=>setTimeout(resolve,320);reader.onerror=reject;reader.readAsArrayBuffer(file);
      });
      const meta={name:file.name.replace(/\.[^.]+$/,'')||file.name,col:state.folders.some(c=>c.id===col)?col:'',tags,desc:''};
      const type=file.name.includes('.')?file.name.split('.').pop().toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,8):'FILE';
      const at=Date.now(),d={...meta,type:type||'FILE',id:newId(),date:at,blob:file,file:file.name,star:false,versions:[{...meta,at,note:'Uploaded '+file.name}]};
      state.items.unshift(d);record(d,'Uploaded');await save();a.progress=100;count++;
    }catch{a.error='Could not read file. Try again.'}
    showQueue();
  }
  busy=false;draw();if(count)toast(count+(count===1?' file':' files')+' added to your library.');
}
function settings(){
  const p=state.profile;
  const body=tab==='Profile'?field('Display name','name',p.name,'Your name','required maxlength="50"')+field('Email address','email',p.email,'name@example.com','type="email"'):
    tab==='Permissions'?'<p>Try the controls available to each role. This demo only changes the interface in this browser.</p>'+['Owner','Viewer'].map(r=>`<label class="choice"><input type="radio" name="role" value="${r}" ${p.role===r?'checked':''}><span><b>${r}</b><small>${r==='Owner'?'Upload, edit, organize and delete datasets.':'Browse, search, star and download datasets.'}</small></span></label>`).join(''):
    select('Start page','start',[['library','Library'],['dashboard','Dashboard'],['collections','Collections']],p.start)+select('Default library view','view',[['grid','Grid'],['list','List']],p.view)+select('Date format','format',[['medium','Dec 20, 2026'],['iso','2026-12-20']],p.format)+`<label class="choice"><input type="checkbox" name="reduce" ${p.reduce?'checked':''}>Reduce motion</label>`;
  return head('Settings')+`<div class="tabs">${['Profile','Permissions','Preferences'].map(t=>btn('tab',t,'','',`data-tab="${t}" aria-pressed="${t===tab}"`)).join('')}</div><form id="settings" class="panel"><h2>${tab}</h2>${body}<div class="end"><button class="primary">Save changes</button></div></form>`;
}


function showDialog(kind,id){
  const d=item(id);dialogKind=kind;dialogId=id;
  const titles={actions:d?.name,manage:folder(id),edit:'Edit dataset',delete:'Delete dataset?',new:'New collection',rename:'Rename collection',deletecol:'Delete collection?',filters:'Filter datasets'};
  const options=values=>[...new Set(values)].sort().map(x=>[x,x]);
  let body='';
  if(kind==='actions')body=btn('download','Download','Download')+btn('edit','Edit dataset','Pencil','',viewer()?'disabled':'')+btn('delete','Delete dataset','Trash2','red',viewer()?'disabled':'');
  if(kind==='manage')body=btn('rename','Rename collection','Pencil')+btn('deletecol','Delete collection','Trash2','red');
  if(kind==='filters')body=select('File type','type',[['','All file types'],...options(state.items.map(d=>d.type))],filters.type)+
    select('Collection','col',groups('All collections'),filters.col)+select('Tag','tag',[['','All tags'],...options(state.items.flatMap(d=>d.tags))],filters.tag)+
    select('Upload date','days',[['','Any time'],['7','Last 7 days'],['30','Last 30 days'],['90','Last 90 days']],filters.days);
  if(kind==='edit')body=field('Dataset name','name',d.name,'','required maxlength="150"')+`<label>Description<textarea name="desc" rows="3" maxlength="800">${esc(d.desc)}</textarea></label>`+field('Tags','tags',d.tags.join(', '),'Comma-separated tags','maxlength="150"')+select('Collection','col',groups(),d.col);
  if(kind==='new'||kind==='rename')body=field('Collection name','name',kind==='new'?'':folder(id),'Collection name','required maxlength="60"');
  if(kind==='delete')body=`<p>Remove “${esc(d.name)}” and its version history from this browser? This cannot be undone.</p>`;
  if(kind==='deletecol')body=`<p>Delete “${esc(folder(id))}”? Its datasets will remain in your library under Unfiled.</p>`;
  const isMenu=['actions','manage'].includes(kind);
  const confirm={filters:'Apply filters',new:'Create collection',delete:'Delete dataset',deletecol:'Delete collection'}[kind]||'Save changes';
  modal.innerHTML=`<form id="dialogform" data-id="${id||''}"><div class="between"><h2 id="dialog-title">${esc(titles[kind])}</h2>${ib('cancel','Close dialog','X')}</div>
  <div class="${isMenu?'menu':''}">${body}</div><span role="alert" class="red"></span>
  ${isMenu?'':`<div class="end">${kind==='filters'?btn('clear','Reset'):btn('cancel','Cancel')}<button class="${kind.startsWith('delete')?'danger':'primary'}">${confirm}</button></div>`}</form>`;
  if(!modal.open)modal.showModal();
  (modal.querySelector('input,select,.menu button')||modal.querySelector('button')).focus();
}
function version(d,meta,note){
  Object.assign(d,meta);
  d.versions.unshift({name:d.name,desc:d.desc,col:d.col,tags:d.tags,note,at:Date.now()});
  record(d,'Updated');
}
document.addEventListener('submit',ev=>{
  ev.preventDefault();
  const f=ev.target,v=Object.fromEntries(new FormData(f)),k=dialogKind,id=dialogId;
  if(v.name!==undefined){
    v.name=v.name.trim();
    if(!v.name){f.elements.namedItem('name').focus();if(modal.open)modal.querySelector('[role=alert]').textContent='Enter a name.';else toast('Enter a name.');return}
  }
  if(f.id==='settings'){
    if(tab==='Preferences'){v.reduce=!!v.reduce;view=v.view}
    Object.assign(state.profile,v);save('Settings saved.');draw();return;
  }
  if(k==='filters'){filters=v;page=1;modal.close();results();return}
  if(viewer())return;
  if((k==='new'||k==='rename')&&state.folders.some(c=>c.id!==id&&c.name.toLowerCase()===v.name.toLowerCase())){
    modal.querySelector('[role=alert]').textContent='This collection already exists.';return;
  }
  if(k==='new')state.folders.push({id:newId(),name:v.name});
  if(k==='rename')state.folders.find(c=>c.id===id).name=v.name;
  if(k==='edit')version(item(id),{...v,tags:parseTags(v.tags)},'Edited metadata');
  if(k==='delete'){
    record(item(id),'Deleted');state.items=state.items.filter(x=>x.id!==id);
  }
  if(k==='deletecol'){
    state.folders=state.folders.filter(c=>c.id!==id);
    state.items.filter(d=>d.col===id).forEach(d=>version(d,{col:''},'Collection removed'));
    if(uploadCol===id)uploadCol='';
  }
  modal.close();save(k.startsWith('delete')?'Deleted.':'Changes saved.');
  if(k==='delete'&&current==='detail')go(back);else draw();
});
document.addEventListener('click',ev=>{
  if(ev.target.closest('.skip')){ev.preventDefault();main.focus();return}
  if(ev.target.closest('a[href^="#"]')){ev.preventDefault();go(ev.target.closest('a').hash.slice(1));return}
  const b=ev.target.closest('[data-act]');
  if(ev.target===$('#shade')){drawer(false);return}
  if(!b||b.disabled)return;
  const k=b.dataset.act,id=b.closest('[data-id]')?.dataset.id,d=item(id),n=Number(b.dataset.index);
  if(viewer()&&['new','edit','manage','delete','deletecol','rename','restore','send'].includes(k))return;
  if(['new','edit','manage','delete','deletecol','rename','filters','actions'].includes(k)){showDialog(k,id);return}
  if(Object.hasOwn(nav,k)){go(k);return}
  switch(k){
    case 'menu':drawer(true);break;
    case 'close':drawer(false);$('[data-act=menu]').focus();break;
    case 'profile':go('settings');break;
    case 'permissions':go('settings/permissions');break;
    case 'tab':tab=b.dataset.tab;draw();$('[data-tab="'+tab+'"]').focus();break;
    case 'cancel':modal.close();break;
    case 'all':case 'starred':starred=k==='starred';page=1;draw();$('[data-act='+k+']').focus();break;
    case 'list':case 'grid':view=k;document.querySelectorAll('.views button').forEach(el=>el.setAttribute('aria-pressed',String(el===b)));results();break;
    case 'remove':delete filters[b.dataset.key];page=1;results();$('[data-act=filters]').focus();break;
    case 'clear':case 'reset':filters={};page=1;modal.close();if(k==='reset'){query='';$('#query').value='';$('#query').focus()}results();break;
    case 'page':case 'next':case 'previous':page=k==='page'?n:page+(k==='next'?1:-1);results();$('#results').scrollIntoView({block:'start'});$('#results [data-act=detail]')?.focus({preventScroll:true});break;
    case 'star':d.star=!d.star;save(d.star?'Added to starred.':'Removed from starred.');b.setAttribute('aria-pressed',String(d.star));b.title=(d.star?'Unstar ':'Star ')+d.name;b.setAttribute('aria-label',b.title);if(starred&&current==='library'){results();$('[data-act=starred]').focus()}break;
    case 'detail':if(['library','search'].includes(current))remember();go('detail/'+id);break;
    case 'back':go(back);break;
    case 'folder':go('library/'+id);break;
    case 'download':{
      modal.close();const a=document.createElement('a');a.href=URL.createObjectURL(d.blob);a.download=d.file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);break
    }
    case 'restore':{
      const v=d.versions[n];version(d,{name:v.name,desc:v.desc,tags:v.tags,col:state.folders.some(c=>c.id===v.col)?v.col:''},'Restored version '+(d.versions.length-n));save('Metadata restored.');draw();break
    }
    case 'recall':query=state.recent[n];$('#query').value=query;page=1;results();break;
    case 'forget':state.recent=[];save();results();break;
    case 'browse':$('#choose').click();break;
    case 'send':sendFiles();break;
    case 'clearqueue':if(!busy){queue=[];showQueue()}break;
    case 'removefile':if(!busy){queue.splice(n,1);showQueue()}break;
  }
});
document.addEventListener('input',ev=>{
  if(ev.target.id==='query'){query=ev.target.value;page=1;results()}
  if(ev.target.name==='uploadTags')uploadTags=ev.target.value;
});
document.addEventListener('change',ev=>{
  if(ev.target.name==='sort'){sort=ev.target.value;page=1;results()}
  if(ev.target.name==='uploadCol')uploadCol=ev.target.value;
  if(ev.target.id==='choose'){enqueue(ev.target.files);ev.target.value=''}
});
for(const event of ['dragover','dragleave','drop'])document.addEventListener(event,ev=>{
  if(current!=='upload')return;
  ev.preventDefault();const drop=ev.target.closest('#drop');if(!drop)return;
  drop.classList.toggle('over',event==='dragover');if(event==='drop')enqueue(ev.dataTransfer.files);
});
document.addEventListener('keydown',ev=>{
  if(modal.open)return;
  if(ev.key==='Escape'&&document.body.classList.contains('drawer')){drawer(false);$('[data-act=menu]').focus()}
  if(ev.key==='Enter'&&ev.target.id==='query'){remember();return}
  if(ev.key==='/'&&!ev.metaKey&&!ev.ctrlKey&&!ev.target.matches('input,textarea,select')){
    ev.preventDefault();drawer(false);if($('#query'))$('#query').focus();else go('search');
  }
});
window.addEventListener('hashchange',()=>route());
matchMedia('(max-width:800px)').addEventListener('change',()=>drawer(false));
(async()=>{
  try{db=await connect();state=await transact(db)}catch{db=null}
  if(!state){state=seed();await save()}
  view=state.profile.view;route();
})();

