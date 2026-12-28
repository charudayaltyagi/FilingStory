/* FilingStory UI. All business validation and financial calculations live in Python. */
const $ = id => document.getElementById(id);
const MAX_BYTES = 10 * 1024 * 1024;
const state = { model:null, source:'Sample data', unit:'lakhs', mode:'amount', selected:0, start:0,
  timelinePage:0, timelineFilter:'all', issuePage:0, issueFilter:'all', financePage:0, request:0 };
const worker = new Worker('./worker.js');
let sampleText, latestRequest = 0;
const fmt = new Intl.NumberFormat('en-IN',{maximumFractionDigits:2,minimumFractionDigits:2});
const number = new Intl.NumberFormat('en-IN',{maximumFractionDigits:2});
const integer = new Intl.NumberFormat('en-IN',{maximumFractionDigits:0});
const safe = x => typeof x === 'string' && x.trim() ? x : 'Not reported';
const truncate=(x,n=120)=>x.length>n?x.slice(0,n)+'…':x;
const present = x => typeof x === 'number' && Number.isFinite(x);
const sign = x => x < 0 ? '−' : '';
const money = (n,unit='auto') => {
  if (!present(n)) return 'Not reported';
  const abs=Math.abs(n);
  if(unit==='auto') unit=abs>=1e7?'crores':abs>=1e5?'lakhs':'rupees';
  const scale=unit==='crores'?1e7:unit==='lakhs'?1e5:1;
  const suffix=unit==='crores'?' Cr':unit==='lakhs'?' L':'';
  // Do not render a non-zero amount as zero after rounding.
  if(abs>0 && abs/scale<.005) return sign(n)+'₹'+number.format(abs)+' (rupees)';
  return sign(n)+'₹'+(unit==='rupees'?number.format(abs):fmt.format(abs/scale))+suffix;
};
const percent = (n,plus=false) => present(n) ? (n<0?'−':plus&&n>0?'+':'')+fmt.format(Math.abs(n))+'%' : '—';
const dateLabel = value => {
  if(!value) return 'Date not reported';
  const d=new Date(value+'T00:00:00Z');
  return Number.isFinite(d.getTime()) ? d.toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}) : value;
};
const el=(tag,cls,text) => {const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
const btn=(text,cls,action)=>{const b=el('button',cls,text);b.type='button';b.addEventListener('click',action);return b;};
const pill=(text,kind='neutral')=>el('span','pill '+kind,text);
const stateView = name => ['loading','empty','error','dashboard'].forEach(id=>$(id).hidden=id!==name);
const today = () => {const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');};
function begin(text,source) {
  if(new Blob([text]).size>MAX_BYTES){showError('This file is larger than 10 MB. Split it into smaller company extracts to keep the browser responsive.');return;}
  state.source=source;
  stateView('loading');$('loadStatus').textContent='Validating filings and constructing the audit trail…';
  latestRequest=++state.request;
  worker.postMessage({id:latestRequest,text,today:today()});
}
function showError(message){latestRequest=++state.request;state.model=null;$('errorMessage').textContent=message;stateView('error');}
function resetUI(){
  state.unit='lakhs';state.mode='amount';state.timelinePage=0;state.timelineFilter='all';state.issuePage=0;state.issueFilter='all';state.financePage=0;
  $('financialDetails').open=false;
  updateToggles();
}
worker.onmessage=({data})=>{
  if(data.id!==latestRequest)return;
  const model=data.result;
  if(model.state==='error'){showError(model.message);return;}
  if(model.state==='empty'){
    state.model=null;$('emptyTitle').textContent=model.company?'No filings supplied for '+model.company:'Bring a company’s story to life';
    $('emptyDescription').textContent='Upload a JSON object containing a company name and a non-empty filings array, or explore the sample.';
    stateView('empty');return;
  }
  state.model=model;state.idCounts=new Map();for(const r of model.records)if(r.id)state.idCounts.set(r.id,(state.idCounts.get(r.id)||0)+1);resetUI();
  state.selected=model.latest?model.years.findIndex(y=>y.year===model.latest.year):Math.max(0,model.years.length-1);
  stateView('dashboard');state.start=Math.max(0,state.selected-capacity()+1);
  renderDashboard();
};
worker.onerror=()=>showError('The local Python engine could not start. Serve the complete app folder using a static web server and reload the page.');
async function loadSample(){
  try{
    $('inputDialog').close();stateView('loading');$('loadStatus').textContent='Loading the original sample…';
    if(sampleText===undefined){
      const res=await fetch('./assets/filings.json');if(!res.ok)throw Error();sampleText=await res.text();
    }
    begin(sampleText,'Sample data');
  }catch(_){showError('The sample JSON is unavailable. Make sure assets/filings.json is included with the static site.');}
}
function openInput(){
  $('jsonInput').value='';$('fileInput').value='';
  if(!$('inputDialog').open)$('inputDialog').showModal();
}
async function readFile(file){
  if(!file)return;
  $('inputDialog').close();
  if(file.size>MAX_BYTES){showError('This file is larger than 10 MB. Please split the extract into smaller files.');return;}
  try{begin(await file.text(),file.name);}catch(_){showError('The selected file could not be read. Please choose it again.');}
}
for(const id of ['openInput','emptyUpload','errorInput'])$(id).addEventListener('click',openInput);
for(const id of ['resetSample','emptySample','errorSample','dialogSample'])$(id).addEventListener('click',loadSample);
$('fileInput').addEventListener('change',e=>readFile(e.target.files[0]));
$('analysePaste').addEventListener('click',()=>{const text=$('jsonInput').value;$('inputDialog').close();begin(text,'Pasted JSON');});
$('clearData').addEventListener('click',()=>{$('inputDialog').close();latestRequest=++state.request;state.model=null;$('emptyTitle').textContent='Bring a company’s story to life';$('emptyDescription').textContent='Upload a company filings JSON or choose the sample to explore the dashboard.';stateView('empty');});
for(const event of ['dragenter','dragover'])$('dropzone').addEventListener(event,e=>{e.preventDefault();$('dropzone').classList.add('drag');});
for(const event of ['dragleave','drop'])$('dropzone').addEventListener(event,e=>{e.preventDefault();$('dropzone').classList.remove('drag');});
$('dropzone').addEventListener('drop',e=>readFile(e.dataTransfer.files[0]));
for(const dialog of document.querySelectorAll('dialog')) dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});

function sourceLabel(idx){const r=state.model.records[idx];return r?.id ? truncate(r.id,60)+(state.idCounts.get(r.id)>1?' · ['+idx+']':'') : 'filings['+idx+']';}
function sourceChip(idx){
  const r=state.model.records[idx];
  const b=btn(sourceLabel(idx),'source-chip',()=>openRecord(idx));
  b.title='Inspect original filings['+idx+']';b.setAttribute('aria-label','Inspect '+sourceLabel(idx)+' at filings['+idx+']');
  return b;
}
function refsInto(container,refs=[],label='Source:',limit=3){
  container.replaceChildren();
  if(!refs.length)return;
  if(label)container.append(el('span','muted',label));
  refs.slice(0,limit).forEach(i=>container.append(sourceChip(i)));
  if(refs.length>limit)container.append(btn('+'+(refs.length-limit)+' more','source-chip',()=>openRefs(refs)));
}
function openSourceDialog(){if(!$('sourceDialog').open)$('sourceDialog').showModal();}
function openMetadata(){
  $('sourceTitle').textContent='Company metadata';$('sourceSubtitle').textContent='Original top-level JSON fields';
  const body=$('sourceBody');body.replaceChildren();const raw=JSON.stringify(state.model.metadata,null,2);
  body.append(el('pre','',raw.length>120000?raw.slice(0,120000)+'\n… (preview limited)':raw));
  if(raw.length>120000)body.append(btn('Download full company metadata','button secondary',()=>{const u=URL.createObjectURL(new Blob([raw],{type:'application/json'}));const a=el('a');a.href=u;a.download='company-metadata.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}));
  openSourceDialog();
}
function openRecord(idx,back){
  const r=state.model.records[idx];if(!r)return;
  $('sourceTitle').textContent=sourceLabel(idx);$('sourceSubtitle').textContent='Original JSON · filings['+idx+']';
  const body=$('sourceBody');body.replaceChildren();
  if(back)body.append(btn('← Back to affected records','text-button',back));
  const tags=el('div','source-line');
  if(r.duplicate)tags.append(pill('Duplicate · excluded from calculations','amber'));
  if(r.superseded)tags.append(pill('Original version · revised','blue'));
  if(r.warning)tags.append(pill('Review recommended','amber'));
  if(tags.children.length)body.append(tags);
  const raw=JSON.stringify(r.raw,null,2);
  body.append(el('pre','',raw.length>120000?raw.slice(0,120000)+'\n… (Preview limited to 120,000 characters)':raw));
  if(raw.length>120000)body.append(btn('Download full original record','button secondary',()=>{
    const url=URL.createObjectURL(new Blob([raw],{type:'application/json'}));
    const a=el('a');a.href=url;a.download='filing-'+idx+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }));
  openSourceDialog();
}
function openRefs(refs,page=0){
  $('sourceTitle').textContent='Affected records';$('sourceSubtitle').textContent=integer.format(refs.length)+' original records';
  const body=$('sourceBody');body.replaceChildren();
  const list=el('div','source-record-list');
  refs.slice(page*12,(page+1)*12).forEach(idx=>{
    const r=state.model.records[idx];
    const b=btn('','source-list-button',()=>openRecord(idx,()=>openRefs(refs,page)));
    b.append(el('strong','',sourceLabel(idx)+' · '+truncate(r.form,120)),el('small','','filings['+idx+'] · '+dateLabel(r.date)));list.append(b);
  });
  body.append(list);
  const p=el('div','pagination');body.append(p);paginate(p,page,refs.length,12,p=>openRefs(refs,p));
  openSourceDialog();
}
function paginate(container,page,total,size,onChange){
  container.replaceChildren();const pages=Math.max(1,Math.ceil(total/size));
  if(pages<=1){container.hidden=true;return;}container.hidden=false;
  const prev=btn('← Previous','',()=>onChange(page-1));prev.disabled=page===0;
  const next=btn('Next →','',()=>onChange(page+1));next.disabled=page>=pages-1;
  container.append(prev,el('span','','Page '+(page+1)+' of '+pages),next);
}
function statCard(label,value,sub,refs=[],kind='',warning=false){
  const c=el('article','card stat-card');
  c.append(el('div','stat-label',label),el('div','stat-value '+kind,value),el('div','stat-sub',sub));
  if(warning)c.append(pill('Review figures','amber'));
  if(refs.length){const line=el('div','source-line stat-sources');refsInto(line,[...new Set(refs)],'',2);c.append(line);}
  return c;
}
function renderSummary(){
  const m=state.model,c=m.company,l=m.latest,e=m.earliest;
  $('dataSource').textContent=state.source;
  $('recordCount').textContent=integer.format(m.records.length)+' raw filings · '+integer.format(m.unique_count)+' unique';
  $('companyName').textContent=truncate(c.name,200);
  document.title='FilingStory — '+truncate(c.name,120);
  const meta=$('companyMeta');meta.replaceChildren();
  meta.append(el('span','','CIN: '+truncate(safe(c.cin),65)),pill('Status: '+truncate(safe(c.status),65),c.status?.toLowerCase()==='active'?'green':c.status&&/struck|dissolved|inactive/i.test(c.status)?'red':'neutral'));
  if(c.incorporation){const s=el('span','','Incorporated '+dateLabel(c.incorporation)+' ');meta.append(s,sourceChip(c.inc_ref));}
  else meta.append(el('span','','Incorporation: Not reported'));
  meta.append(btn(c.name.length>200?'Full company name / source':'Company source','source-chip',openMetadata));
  const isSample=state.source==='Sample data';$('datasetBadge').replaceChildren(pill(isSample?'Fictional sample':'User-provided data',isSample?'blue':'neutral'));
  const note=$('datasetNote');note.hidden=!c.note;note.textContent=c.note?'Dataset note: '+truncate(c.note,500)+(c.note.length>500?' (full note in Company source)':''):'';
  const stats=$('statGrid');stats.replaceChildren();
  const yr=l?'FY '+l.label:'No reported accounts';
  const margin=l&&present(l.revenue)&&present(l.profit)&&l.revenue>0?(l.profit/l.revenue*100):null;
  stats.append(statCard('Revenue',money(l?.revenue),yr,l?.refs||[],'',Boolean(l?.warning)),
    statCard('Profit / loss',money(l?.profit),yr,l?.refs||[],present(l?.profit)?l.profit<0?'negative':'positive':'',Boolean(l?.warning)),
    statCard('Profit margin',percent(margin),present(margin)?'Profit ÷ revenue · '+yr:'Revenue or profit unavailable',l?.refs||[],present(margin)&&margin<0?'negative':''),
    statCard('Revenue YoY',percent(l?.revenue_yoy,true),present(l?.revenue_yoy)?'Prior financial year comparison':'No comparable prior year',[...(l?.refs||[]),...(l?.comparison_refs||[])],present(l?.revenue_yoy)?l.revenue_yoy<0?'negative':'positive':'',Boolean(l?.growth_warning)));
  const phrases=[],storyRefs=[];
  if(c.incorporation){phrases.push('The company was incorporated on '+dateLabel(c.incorporation)+'.');storyRefs.push(c.inc_ref);}
  if(l){
    phrases.push('In its latest reported period, FY '+l.label+', it reported '+(present(l.revenue)?money(l.revenue)+' in revenue':'no usable revenue figure')+' and '+(present(l.profit)?money(Math.abs(l.profit))+(l.profit<0?' in losses':' in profit'):'no usable profit figure')+'.');storyRefs.push(...l.refs);
    if(e&&e!==l&&e.year!==l.year&&present(e.revenue)&&present(l.revenue)){phrases.push('The earliest available revenue was '+money(e.revenue)+' in FY '+e.label+'.');storyRefs.push(...e.refs);}
    if(m.loss_years.length){phrases.push('Reported losses occurred in '+(m.loss_years.length>4?number.format(m.loss_years.length)+' financial years':m.loss_years.map(y=>'FY '+y).join(', '))+'.');m.years.filter(y=>present(y.profit)&&y.profit<0).forEach(y=>storyRefs.push(...y.refs));}
    const gap=m.years.some(y=>y.state!=='Reported');
    const flagged=m.years.some(y=>y.warning);
    if(gap||flagged)phrases.push((gap?'The financial history has gaps':'Some financial values warrant review')+(gap&&flagged?', and unusual figures warrant review':'')+'; the chart uses only reported, comparable data.');
  }else phrases.push('No usable annual accounts are available in this extract. Review the filing timeline and data quality report for what was supplied.');
  if(m.issues.some(i=>i.title==='Possible loan chronology contradiction'))phrases.push('A possible loan chronology contradiction needs review.');
  for(const i of m.issues)if(i.title==='Possible loan chronology contradiction')storyRefs.push(...i.refs);
  $('storyHeadline').textContent=l?'The company in one minute':'What is known from these filings';
  $('storyText').textContent=phrases.join(' ');
  refsInto($('storySources'),[...new Set(storyRefs)],'Based on:',4);
  const q=m.quality;
  $('confidenceTitle').replaceChildren(pill(q.critical||q.warning?'Review recommended':'No high-priority flags',q.critical?'red':q.warning?'amber':'green'));
  $('confidenceText').textContent=integer.format(q.critical)+' critical · '+integer.format(q.warning)+' warnings · '+integer.format(q.info)+' notes. '+(q.critical||q.warning?'Some figures or events need attention.':'No critical or warning issues were detected by the configured checks.');
}
function capacity(){
  const w=$('chartWrap').getBoundingClientRect().width;
  return (w||window.innerWidth)<450?5:(w||window.innerWidth)<650?7:10;
}
const svgNS='http://www.w3.org/2000/svg';
function se(tag,attrs={},label){const e=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);if(label!==undefined)e.textContent=label;return e;}
function niceStep(range){const raw=range/4;const pow=10**Math.floor(Math.log10(raw||1));const factor=raw/pow;return (factor<=1?1:factor<=2?2:factor<=5?5:10)*pow;}
function updateToggles(){
  document.querySelectorAll('[data-unit]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.unit===state.unit)));
  document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===state.mode)));
  document.querySelectorAll('[data-issue]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.issue===state.issueFilter)));
}
function renderChart(){
  if(!state.model||$('dashboard').hidden)return;
  const years=state.model.years, wrap=$('chartWrap');wrap.replaceChildren();
  const growth=state.mode==='growth',scale=state.unit==='lakhs'?1e5:1e7;
  $('axisLabel').textContent=growth?'Year-on-year change (%)':state.unit==='lakhs'?'INR in lakhs':'INR in crores';
  const legend=$('chartLegend');legend.replaceChildren();
  const revenue=el('span','legend-item');revenue.append(el('span','legend-square revenue'),el('span','',growth?'Revenue YoY':'Revenue'));legend.append(revenue);
  const profit=el('span','legend-item');profit.append(el('span','legend-square profit'),el('span','',growth?'Profit YoY':'Profit'));legend.append(profit);
  const loss=el('span','legend-item');loss.append(el('span','legend-square loss'),el('span','',growth?'Decrease':'Loss'));legend.append(loss);
  const flagged=el('span','legend-item');flagged.append(el('span','legend-square flagged'),el('span','','Review'));legend.append(flagged);
  if(!years.length){wrap.append(el('div','state muted','No financial series available.'));$('chartRange').textContent='';$('chartPrev').disabled=true;$('chartNext').disabled=true;return;}
  const max=capacity();state.start=Math.max(0,Math.min(state.start,Math.max(0,years.length-max)));
  const visible=years.slice(state.start,state.start+max);
  $('chartRange').textContent='FY '+visible[0].label+' – '+visible.at(-1).label;
  $('chartPrev').disabled=state.start===0;$('chartNext').disabled=state.start+max>=years.length;
  const width=Math.max(220,wrap.clientWidth),height=wrap.clientHeight||272;
  const left=growth?62:47,right=8,top=13,bottom=39,pw=width-left-right,ph=height-top-bottom;
  const value=(r,k)=>growth?r[k+'_yoy']:present(r[k])?r[k]/scale:null;
  // Scale from all years so browsing does not create misleading scale changes.
  const values=years.flatMap(r=>[value(r,'revenue'),value(r,'profit')]).filter(present);
  let min=Math.min(0,...values),maxv=Math.max(0,...values);
  if(maxv===min)maxv=min+1;
  const step=niceStep(maxv-min);min=Math.floor(min/step)*step;maxv=Math.ceil(maxv/step)*step;
  const y=v=>top+(maxv-v)/(maxv-min)*ph;
  const svg=se('svg',{viewBox:'0 0 '+width+' '+height,role:'group','aria-label':'Financial bar chart. Select a year for details.'});
  const labelTick=v=>{if(v===0)return '0';if(growth)return number.format(v)+'%';return number.format(v);};
  for(let i=0,n=Math.round((maxv-min)/step);i<=n;i++){
    const v=min+i*step, yy=y(v);
    svg.append(se('line',{x1:left,y1:yy,x2:width-right,y2:yy,stroke:v===0?'#a7b9ad':'#e7eee8','stroke-width':v===0?1.3:1,'stroke-dasharray':v===0?'none':'3 4'}),se('text',{x:left-7,y:yy+3.5,'text-anchor':'end'},labelTick(v)));
  }
  const gap=pw/visible.length,barW=Math.min(27,Math.max(5,gap*.28));
  visible.forEach((row,i)=>{
    const index=state.start+i,x=left+gap*(i+.5),selected=index===state.selected;
    const g=se('g',{class:'chart-target',tabindex:'0',role:'button','aria-label':'FY '+row.label+', revenue '+money(row.revenue)+', profit '+money(row.profit)+'. Select for details.'});
    const highlight=se('rect',{class:'highlight',x:left+gap*i+2,y:top-3,width:Math.max(1,gap-4),height:ph+29,rx:5,fill:selected?'#eaf5ed':'transparent','fill-opacity':'.85',stroke:'transparent'});
    g.append(highlight);
    const a=value(row,'revenue'),b=value(row,'profit');
    if(!present(a)&&!present(b)){
      g.append(se('rect',{x:x-barW,y:top+ph*.3,width:barW*2,height:ph*.4,rx:3,fill:'none',stroke:'#91aa99','stroke-dasharray':'3 4'}),se('text',{x,y:top+ph*.52,'text-anchor':'middle'},'—'));
    }else{
      for(const [v,shift,color] of [[a,-barW-2,'#176e61'],[b,2,'#8bbfa2']]){
        if(!present(v))continue;
        const topY=Math.min(y(v),y(0)),hh=Math.max(v===0?1:2,Math.abs(y(v)-y(0)));
        g.append(se('rect',{x:x+shift,y:topY,width:barW,height:hh,rx:Math.min(3,hh/2),fill:v<0?'#bb5b50':color}));
      }
    }
    const label=se('text',{x,y:height-10,'text-anchor':'middle',class:selected?'current-label':''},row.label.slice(2));
    g.append(label);
    if(row.warning){g.append(se('circle',{cx:x,cy:top-5,r:3,fill:'#b98235'}));}
    g.append(se('title',{},'FY '+row.label+'\nRevenue: '+money(row.revenue,state.unit)+'\nProfit: '+money(row.profit,state.unit)+'\nRevenue YoY: '+percent(row.revenue_yoy,true)+'\n'+row.state));
    g.addEventListener('click',()=>selectYear(index));
    g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();selectYear(index);requestAnimationFrame(()=>wrap.querySelectorAll('.chart-target')[index-state.start]?.focus());}});
    svg.append(g);
  });
  wrap.append(svg);
}
function renderYear(){
  const row=state.model.years[state.selected],c=$('yearCard');c.replaceChildren();
  c.append(el('div','eyebrow','SELECTED PERIOD'));
  if(!row){c.append(el('h3','','No accounts'),el('p','year-desc','No financial year was available.'));return;}
  c.append(el('h3','','FY '+row.label),el('div','year-desc',row.state==='Reported'?'Reported financials':row.state));
  for(const [key,label] of [['revenue','Revenue'],['profit','Profit / loss']]){
    const block=el('div','year-metric');
    const v=row[key],growth=row[key+'_yoy'],delta=row[key+'_delta'];
    block.append(el('div','stat-label',label),el('div','stat-value '+(present(v)&&v<0?'negative':''),money(v,state.unit)));
    let change='YoY: not comparable';
    if(present(growth))change=percent(growth,true)+' YoY';
    else if(present(delta))change=(delta>0?'+':'')+money(delta,state.unit)+' absolute change (percentage not meaningful)';
    block.append(el('div','metric-delta '+(present(growth)?growth<0?'negative':'positive':''),change));c.append(block);
  }
  if(row.state!=='Reported')c.append(el('div','year-warning','No usable values are shown. Missing information is never converted to zero.'));
  else if(row.growth_warning||row.warning)c.append(el('div','year-warning','⚠ Reported figures or adjacent-year comparisons are flagged. No value has been corrected or inferred.'));
  const line=el('div','source-line');refsInto(line,[...new Set([...row.refs,...row.comparison_refs])],'Financial and YoY sources:',3);c.append(line);
}
function selectYear(index,ensure=true){if(!state.model.years[index])return;state.selected=index;if(ensure&&(index<state.start||index>=state.start+capacity()))state.start=Math.max(0,index-capacity()+1);$('yearSelect').value=String(index);renderChart();renderYear();if($('financialDetails').open)renderFinancialTable();}
function renderFinancialTable(){
  const model=state.model,years=model.years,wrap=$('financialTable');wrap.replaceChildren();
  if(!years.length){wrap.append(el('p','muted','No account periods available.'));return;}
  const table=el('table','fin-table');const thead=el('thead');const hr=el('tr');
  for(const h of ['Financial year','Revenue','Profit / loss','Revenue YoY','Profit YoY','Source'])hr.append(el('th','',h));thead.append(hr);table.append(thead);
  const body=el('tbody');
  years.slice(state.financePage*10,(state.financePage+1)*10).forEach((r)=>{
    const tr=el('tr',r===years[state.selected]?'selected-row':'');
    const cells=[['Financial year','FY '+r.label+(r.warning?' ⚠':'')],['Revenue',money(r.revenue,state.unit)],['Profit / loss',money(r.profit,state.unit)],['Revenue YoY',percent(r.revenue_yoy,true)],['Profit YoY',percent(r.profit_yoy,true)]];
    for(const [label,value] of cells){const td=el('td','',value);td.dataset.label=label;tr.append(td);}
    const td=el('td');td.dataset.label='Source';const line=el('div','source-line');refsInto(line,[...new Set([...r.refs,...r.comparison_refs])],'',3);if(!r.refs.length)line.append(el('span','muted',r.state));td.append(line);tr.append(td);body.append(tr);
  });
  table.append(body);wrap.append(table);
  paginate($('financialPagination'),state.financePage,years.length,10,p=>{state.financePage=p;renderFinancialTable();});
}
function renderFinancials(){
  const years=state.model.years,select=$('yearSelect');select.replaceChildren();
  years.forEach((y,i)=>{const option=el('option','','FY '+y.label+(y.state!=='Reported'?' · '+y.state:''));option.value=i;select.append(option);});
  select.disabled=!years.length;select.value=state.selected;
  renderChart();renderYear();renderFinancialTable();
}
document.querySelectorAll('[data-unit]').forEach(b=>b.addEventListener('click',()=>{state.unit=b.dataset.unit;updateToggles();renderChart();renderYear();renderFinancialTable();}));
document.querySelectorAll('[data-mode]').forEach(b=>b.addEventListener('click',()=>{state.mode=b.dataset.mode;updateToggles();renderChart();}));
$('yearSelect').addEventListener('change',e=>selectYear(Number(e.target.value)));
$('chartPrev').addEventListener('click',()=>{state.start=Math.max(0,state.start-capacity());renderChart();});
$('chartNext').addEventListener('click',()=>{state.start=Math.min(Math.max(0,state.model.years.length-capacity()),state.start+capacity());renderChart();});
let resizeTimer;new ResizeObserver(()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>{if(state.model&&!$('dashboard').hidden){if(state.selected<state.start||state.selected>=state.start+capacity())state.start=Math.max(0,state.selected-capacity()+1);renderChart();}},80);}).observe($('chartWrap'));

function eventDescription(r){
  const v=r.values||{},n=x=>present(x)?integer.format(x):'Not reported';
  switch(r.form){
    case 'Incorporation':return 'Reported capital '+money(v.capital_inr)+'. Directors: '+(v.directors?.length?v.directors.join(', '):'Not reported')+'.';
    case 'Accounts':return (r.fy!==null?'FY '+r.fy+'-'+String((r.fy+1)%100).padStart(2,'0')+' · ':'')+'Revenue '+money(v.revenue)+' · Profit / loss '+money(v.profit)+(typeof r.raw?.note==='string'?' · '+r.raw.note:'');
    case 'Annual return':return (r.fy!==null?'FY '+r.fy+'-'+String((r.fy+1)%100).padStart(2,'0')+' · ':'')+n(v.shareholders)+' reported shareholders.';
    case 'Share allotment':return n(v.shares)+' shares allotted · '+money(v.raised_inr)+' reportedly raised.';
    case 'Loan registered':return 'Reported loan registration · '+safe(v.lender)+' · '+money(v.amount_inr)+'.';
    case 'Loan repaid':return 'Reported repayment · '+safe(v.lender)+' · '+money(v.amount_inr)+'. Loan identity not verified.';
    case 'Director left':return safe(v.name)+' · departure reported.';
    case 'Director joined':return safe(v.name)+' · appointment reported.';
    default:return 'No interpretation is available for this filing type. Inspect the original source.';
  }
}
function renderTimeline(){
  const m=state.model,filter=state.timelineFilter,items=m.timeline.flatMap(g=>g.refs.map(ref=>({group:g.year,ref}))).filter(item=>filter==='all'||m.records[item.ref].form===filter);
  $('timelineCount').textContent=integer.format(items.length)+' records';
  const start=state.timelinePage*10;const page=items.slice(start,start+10);const list=$('timelineList');list.replaceChildren();
  $('timelinePageInfo').textContent=items.length?(start+1)+'–'+Math.min(start+10,items.length)+' of '+integer.format(items.length):'No records';
  let current=null,events;
  for(const item of page){
    if(item.group!==current){
      current=item.group;const group=el('div','timeline-group');
      group.append(el('div','timeline-year',item.group));events=el('div','timeline-events');group.append(events);list.append(group);
    }
    const r=m.records[item.ref],event=el('article','event');
    const header=el('div','event-heading'),title=el('div');title.append(el('div','event-date',(r.date?'Filed ':'')+dateLabel(r.date)),el('div','event-title',truncate(r.form,150)));header.append(title);
    const tags=el('div','event-tags');if(r.superseded)tags.append(pill('Original version','blue'));
    if(r.raw?.note&&typeof r.raw.note==='string'&&/\brevised\b/i.test(r.raw.note))tags.append(pill('Revised','green'));
    if(r.warning)tags.append(pill('Review','amber'));
    if(r.future)tags.append(pill('Future-dated','amber'));
    if(tags.children.length)header.append(tags);event.append(header);
    const desc=eventDescription(r);event.append(el('p','event-desc',desc.length>1200?desc.slice(0,1200)+'… (see source for full text)':desc));
    const refs=el('div','source-line');refsInto(refs,[r.index],'Filing:',1);event.append(refs);events.append(event);
  }
  if(!page.length)list.append(el('p','muted','No records match this filter.'));
  paginate($('timelinePagination'),state.timelinePage,items.length,10,p=>{state.timelinePage=p;renderTimeline();});
}
function initTimeline(){
  const filter=$('timelineFilter');filter.replaceChildren();const all=el('option','','All filing types');all.value='all';filter.append(all);
  const types=[...new Set(state.model.records.filter(r=>!r.duplicate).map(r=>r.form))].sort();
  types.forEach(t=>{const opt=el('option','',t.length>100?t.slice(0,100)+'…':t);opt.value=t;filter.append(opt);});
  filter.value='all';renderTimeline();
}
$('timelineFilter').addEventListener('change',e=>{state.timelineFilter=e.target.value;state.timelinePage=0;renderTimeline();});

const severityLabels={critical:'Critical',warning:'Warning',info:'Note'};
function renderQualitySummary(){
  const q=state.model.quality,wrap=$('qualitySummary');wrap.replaceChildren();
  for(const [key,label,icon] of [['critical','Critical issues','!'],['warning','Warnings','△'],['info','Processing notes','✓']]){
    const c=el('div','card quality-tile');c.append(el('div','quality-icon '+key,icon));
    const copy=el('div');copy.append(el('div','quality-value',integer.format(q[key])),el('div','quality-caption',label));c.append(copy);wrap.append(c);
  }
}
function renderIssues(){
  const all=state.model.issues;
  const priority={critical:0,warning:1,info:2};
  const rank=i=>i.title.startsWith('Unusual revenue')?0:i.title.startsWith('Unusual profit')?1:/duplicate|conflict/i.test(i.title)?2:3;
  const issues=all.filter(i=>state.issueFilter==='all'||i.severity===state.issueFilter).sort((a,b)=>priority[a.severity]-priority[b.severity]||rank(a)-rank(b));
  $('issueCount').textContent=integer.format(all.length)+' findings';
  const start=state.issuePage*5,list=$('issueList');list.replaceChildren();
  $('issuePageInfo').textContent=issues.length?(start+1)+'–'+Math.min(start+5,issues.length)+' of '+integer.format(issues.length):'0 findings';
  for(const i of issues.slice(start,start+5)){
    const card=el('article','issue'),header=el('div','issue-heading');
    header.append(pill(severityLabels[i.severity],i.severity==='critical'?'red':i.severity==='warning'?'amber':'blue'),el('h3','',i.title));card.append(header,el('p','issue-detail',i.detail));
    if(i.path)card.append(el('div','issue-path','Affected path: '+i.path));
    const action=el('div','issue-action','Handled: '+i.action);card.append(action);
    if(i.refs.length){const refs=el('div','source-line');refsInto(refs,i.refs,'Affected records:',3);card.append(refs);}
    list.append(card);
  }
  if(!issues.length)list.append(el('p','muted','No findings in this category.'));
  paginate($('issuePagination'),state.issuePage,issues.length,5,p=>{state.issuePage=p;renderIssues();});
}
document.querySelectorAll('[data-issue]').forEach(b=>b.addEventListener('click',()=>{state.issueFilter=b.dataset.issue;state.issuePage=0;updateToggles();renderIssues();}));
function renderDashboard(){renderSummary();renderFinancials();initTimeline();renderQualitySummary();renderIssues();}
loadSample();
if('serviceWorker' in navigator && location.protocol!=='file:'){
  navigator.serviceWorker.register('./sw.js').catch(()=>{}); // App also runs from a local static server without service workers.
}
