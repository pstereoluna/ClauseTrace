'use strict'
const $ = id => document.getElementById(id)
const docs = [], historyLog = []
let revision = 0, report, active = 0, role, reviewer = '', busy = false
function add(parent, type, value, cls='') {
  const el = document.createElement(type)
  el.textContent = value
  el.className = cls
  parent.append(el)
  return el
}
async function task(action) {
  if (busy) return
  busy = true
  document.querySelector('main').inert = true
  $('notice').textContent = ''
  try { await action() }
  catch (err) { $('notice').textContent = err.message }
  finally { busy = false; document.querySelector('main').inert = false }
}
async function post(url, data, file=false) {
  const res = await fetch(url,{method:'POST',headers:{'Content-Type':file?'application/octet-stream':'application/json'},
    body:file?data:JSON.stringify(data)})
  if (!res.ok) throw Error(await res.json())
  return url==='/workpaper'?res.blob():res.json()
}
function change() {
  revision++
  report = null
  $('notice').textContent = 'Sources changed. Reconcile again to update checks.'
  $('airesult').textContent = ''
  render()
}
function current() { return docs[active].pages[Number($('page').value)] }
function displayPage() {
  const p = current()
  $('text').value = p.text
  $('raw').textContent = p.original
  $('edited').textContent = p.text===p.original?'Original extraction':'Edited · original retained'
}
function selectDoc(i=0) {
  active=i
  $('list').replaceChildren()
  docs.forEach((d,k)=>{
    const line=add($('list'),'div','','doc')
    const btn=add(line,'button','D'+String(k+1).padStart(2,'0')+' · '+d.role+' · '+d.name,k===i?'active':'')
    btn.onclick=()=>selectDoc(k)
    const del=add(line,'button','×')
    del.setAttribute('aria-label','Remove '+d.name)
    del.onclick=()=>{if(confirm('Remove this record and reset current checks?')){ docs.splice(k,1);change();selectDoc() }}
  })
  $('editor').hidden=!docs.length
  if(!docs.length){$('text').value='';$('raw').textContent='';$('name').textContent='';return}
  $('name').textContent=docs[i].name
  $('page').replaceChildren()
  docs[i].pages.forEach((p,j)=>$('page').add(new Option(p.method+(p.page?' · '+p.page:''),j)))
  displayPage()
}
$('page').onchange=displayPage
$('text').oninput=()=>{
  const p=current()
  if(p.text===$('text').value)return
  p.text=$('text').value
  $('edited').textContent=p.text===p.original?'Original extraction':'Edited · original retained'
  if(report || $('airesult').textContent)change()
}
document.querySelectorAll('[data-role]').forEach(b=>b.onclick=()=>{
  role=b.dataset.role
  if(role==='contract' && docs.some(d=>d.role===role)){ $('notice').textContent='Remove the existing contract first.';return }
  $('files').multiple=role!=='contract'
  $('files').accept='.txt,.pdf,.docx,.png,.jpg,.jpeg,.heic'+(role==='payment'?',.csv':'')
  $('files').click()
})
$('files').onchange=()=>task(async()=>{
  const chosen=Array.from($('files').files)
  $('files').value=''
  const batch=[]
  for(const file of chosen){
    $('notice').textContent='Reading '+file.name+' locally…'
    const ext=file.name.split('.').pop().toLowerCase()
    if(ext==='csv' && role!=='payment')throw Error('CSV is supported for payments only.')
    if(file.size>20971520)throw Error('20 MB limit per file.')
    const pages=await post('/import/'+encodeURIComponent(ext),file,true)
    if(ext==='csv')pages.forEach(p=>batch.push({role,name:file.name+' #'+p.page,pages:[p]}))
    else batch.push({role,name:file.name,pages})
  }
  if(batch.length+docs.length>150)throw Error('Maximum 150 records per case.')
  const i=docs.length
  docs.push(...batch);change();selectDoc(i)
})
async function run() {
  if(docs.some(d=>d.pages.some(p=>!p.text.trim())))throw Error('An empty page requires review. Check each source page.')
  $('notice').textContent='Comparing records…'
  report=await post('/audit',docs)
  $('notice').textContent='Select a check to inspect its source lines and record a decision.'
  render()
}
$('run').onclick=()=>task(run)
function clearCase(){
  if(docs.length && !confirm('Discard the current case and review notes? Export first to keep a copy.'))return false
  docs.length=historyLog.length=0
  $('filter').selectedIndex=0
  change();selectDoc();$('notice').textContent=''
  return true
}
$('reset').onclick=clearCase
$('demo').onclick=$('try').onclick=()=>task(async()=>{
  const sample=await (await fetch('/demo.json')).json()
  if(!clearCase())return
  sample.forEach(([role,name,text])=>docs.push({role,name,pages:[{method:'Sample',page:1,original:text,text}]}))
  selectDoc();await run()
})
$('ai').onclick=()=>task(async()=>{
  const c=docs.find(d=>d.role==='contract')
  if(!c)throw Error('Load a contract first.')
  const lines=c.pages.flatMap(p=>p.text.split(/\r?\n/).filter(s=>/pay|net\s*\d|renew|terminat/i.test(s)).map(s=>({s,p})))
  if(!lines.length)throw Error('No candidate deadline lines. Use Clause review to inspect individual clauses.')
  const el=$('airesult')
  el.textContent='Reviewing on this Mac…'
  const results=await post('/review',lines.slice(0,24).map(x=>x.s).join('\n'))
  el.textContent='Advisory only · '+results.length+' of '+lines.length+' candidate lines'
  results.forEach((r,i)=>{const p=lines[i].p;add(el,'p',(p.page?'p. '+p.page+' · ':'')+(r.days?r.topic+' · '+r.days+' '+r.unit:r.reason)+'\n“'+r.source+'”')})
  $('notice').textContent='AI term check complete. Rule calculations are unchanged.'
})
const latest=r=>historyLog.slice().reverse().find(x=>x.id===r.id&&x.revision===revision)
function render() {
  const rows=report?.rows||[]
  $('stats').replaceChildren()
  for(const [label,count] of [['Records',docs.length],['Matched',rows.filter(r=>r.status==='Match').length],
      ['Exceptions',rows.filter(r=>r.status==='Exception').length],['Need evidence',rows.filter(r=>r.status==='Review').length]]){
    const box=add($('stats'),'div','');add(box,'small',label);add(box,'b',count)
  }
  $('save').disabled=!report
  $('blank').hidden=!!report
  $('panel').replaceChildren();$('details').replaceChildren();$('log').replaceChildren()
  $('logtitle').textContent='Review history ('+historyLog.length+')'
  historyLog.slice().reverse().forEach(h=>add($('log'),'div',[h.time,h.revision===revision?'Current':'Prior inputs',h.scope,h.title,h.who,h.decision,h.note].join(' · '),'log'))
  if(!report)return
  const table=add($('panel'),'table','')
  const headers=add(table,'tr','')
  for(const label of ['Check','Expected','Observed','Result','Review'])add(headers,'th',label)
  const filter=$('filter').selectedIndex
  for(const r of rows) {
    const h=latest(r)
    if((filter===1&&r.status==='Match')||(filter===2&&h)||(filter===3&&!h))continue
    const tr=add(table,'tr','')
    const name=add(tr,'td',r.title);add(name,'small',r.scope)
    add(tr,'td',r.expected)
    const actual=add(tr,'td',r.actual);add(actual,'small',r.detail)
    add(add(tr,'td',''),'span',r.status,'pill '+r.status)
    add(add(tr,'td',''),'button',h?.decision||'Inspect').onclick=()=>inspect(r)
  }
  if(table.rows.length===1)add($('panel'),'p','No checks in this filter.')
}
$('filter').onchange=render
function inspect(r){
  const box=$('details');box.replaceChildren()
  add(box,'h3',r.title+' · '+r.scope)
  if(!r.evidence.length)add(box,'p','No recognized fields. Inspect the source documents on the left.')
  for(const id of r.evidence){
    const e=report.evidence.find(x=>x.id===id)
    const q=add(box,'div','','quote')
    add(q,'small',id+' · '+e.name+' · '+e.method+(e.page?' '+e.page:'')+' · line '+e.line+(e.edited?' · edited':''))
    add(q,'button',e.text+' ↗').onclick=()=>{
      selectDoc(Number(e.doc.slice(1))-1)
      $('page').selectedIndex=docs[active].pages.findIndex(p=>p.page===e.page)
      displayPage()
      const input=$('text'),lines=input.value.split('\n')
      const pos=lines.slice(0,e.line-1).reduce((n,s)=>n+s.length+1,0)
      input.focus();input.setSelectionRange(pos,pos+lines[e.line-1].length)
    }
  }
  const row=add(box,'div','','toolbar')
  const who=add(row,'input','');who.placeholder='Reviewer';who.value=reviewer
  const decision=add(row,'select','');decision.setAttribute('aria-label','Disposition')
  for(const item of ['Follow up','Explained','Confirmed','Escalate'])decision.add(new Option(item))
  const note=add(box,'textarea','');note.rows=2;note.placeholder='Reason and supporting reference'
  const save=add(box,'button','Record review','primary')
  save.onclick=()=>{
    if(!who.value.trim()||!note.value.trim()){note.placeholder='Enter both reviewer and reason';(!who.value.trim()?who:note).focus();return}
    reviewer=who.value.trim()
    historyLog.push({revision,id:r.id,time:new Date().toISOString(),who:reviewer,decision:decision.value,
                     title:r.title,scope:r.scope,note:note.value.trim(),outcome:r.status,expected:r.expected,actual:r.actual,
                     sources:r.evidence.map(id=>report.evidence.find(e=>e.id===id)).map(e=>e.name+' · '+(e.page||'–')+' · '+e.text).join(' / ')})
    render();$('notice').textContent='Review recorded. Export Excel to retain it.'
  }
  box.scrollIntoView({block:'nearest'})
}
$('save').onclick=()=>task(async()=>{
  const blob=await post('/workpaper',{docs,history:historyLog,revision})
  const a=document.createElement('a')
  a.href=URL.createObjectURL(blob);a.download='ClauseTrace-workpaper.xlsx';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
  $('notice').textContent='Workpaper generated. The file contains source text.'
})
render()
