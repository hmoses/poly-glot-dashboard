(function(){
'use strict';
const input=document.getElementById('ops-file'),status=document.getElementById('ops-status'),report=document.getElementById('ops-report');
if(!input||!report)return;
const sections=[
 ['Totals','totals',['reported_events','observed_installations']],
 ['Remote configuration','configuration',['platform','revision','draft_retry_limit','draft_retry_delay_ms','telemetry_enabled','demo_animation_enabled','live_compare_enabled']],
 ['Release health · 7 days','release_health',['platform','build','event','environment','events','installations','last_seen']],
 ['Funnel milestones · 30 days','funnel',['platform','cohort','environment','event','installations']],
 ['Subscription reconciliation candidates','subscription_review',['environment','observed_chains','unexpired_chains','unlinked_active_chains','missing_expiry','stale_active_chains']],
 ['Alert candidates · 24 hours','alerts',['platform','build','event','events','installations']],
 ['Database connections','connections',['connections','max_connections']]
];
function node(tag,text){const el=document.createElement(tag);if(text!==undefined)el.textContent=String(text);return el}
function render(data){
 if(data?.schema!==1||!sections.every(([,k])=>Array.isArray(data[k])&&data[k].length<=1000))throw Error('Unsupported report schema');
 report.replaceChildren();
 for(const [title,key,columns] of sections){
 const box=node('section'),heading=node('h3',title);box.append(heading);
 if(!data[key].length){box.append(node('p','No records in this report.'));report.append(box);continue;}
 const wrap=node('div');wrap.style.cssText='overflow-x:auto;max-width:100%';const table=node('table');table.style.cssText='width:100%;border-collapse:collapse;font-size:.84rem';
 const thead=node('thead'),tr=node('tr');for(const col of columns){const th=node('th',col.replaceAll('_',' '));th.style.cssText='text-align:left;padding:8px;border-bottom:1px solid #777';tr.append(th);}thead.append(tr);table.append(thead);
 const body=node('tbody');for(const row of data[key]){const tr=node('tr');for(const col of columns){const v=row&&row[col],td=node('td',typeof v==='string'||typeof v==='number'||typeof v==='boolean'?v:'—');td.style.cssText='padding:8px;border-bottom:1px solid #7774;overflow-wrap:anywhere';tr.append(td);}body.append(tr);}table.append(body);wrap.append(table);box.append(wrap);report.append(box);
 }
 status.textContent='Report loaded locally · '+String(data.generated_at||'Unknown timestamp');
}
input.addEventListener('change',async()=>{report.replaceChildren();try{const file=input.files?.[0];if(!file||file.size>1048576)throw Error('Select a report under 1 MB');render(JSON.parse(await file.text()));}catch(e){report.replaceChildren();status.textContent='Unable to read the report. Select the generated operations-report.json file.';}});
})();
