(function(){
'use strict';
const sections=[
 ['Activation and onboarding', [['first_prompt_entered','First prompt entered'],['first_provider_handoff','First provider handoff'],['first_response_imported','First collected response'],['first_comparison_completed','First comparison completed'],['guided_tour_started','Guided tour started'],['guided_tour_completed','Guided tour completed'],['guided_tour_skipped','Guided tour skipped']]],
 ['Provider and response reliability', [['provider_handoff_succeeded','Provider handoff succeeded'],['provider_handoff_failed','Provider handoff failed'],['response_paste_succeeded','Response paste succeeded'],['response_paste_failed','Response paste failed'],['response_imported','Response imported'],['response_import_failed','Response import failed']]],
 ['Compare and export', [['live_compare_started','Live Compare started'],['live_compare_completed','Live Compare completed'],['live_compare_failed','Live Compare failed'],['export_responses_succeeded','Export succeeded'],['export_responses_failed','Export failed'],['export_responses_cancelled','Export cancelled'],['magic_studio_handoff_completed','Magic Studio handoff completed']]],
 ['Checkout and restore', [['purchase_tapped','Purchase tapped'],['checkout_requested','Checkout requested'],['checkout_preflight_passed','Checkout preflight passed'],['checkout_preflight_failed','Checkout preflight failed'],['storekit_purchase_invoked','StoreKit invoked'],['checkout_immediate_cancel','Immediate checkout return'],['checkout_pending','Checkout pending'],['checkout_recovery_shown','Recovery shown'],['checkout_retry','Checkout retry'],['purchase_success','Client-observed purchase success'],['purchase_failed','Purchase failure'],['post_checkout_resume_completed','Post-checkout continuation'],['subscription_verification_completed','Subscription verification completed'],['restore_requested','Restore requested'],['restore_succeeded','Restore succeeded'],['restore_no_entitlement','Restore: no entitlement'],['restore_failed','Restore failed'],['trial_started','Trial state observed'],['paid_entitlement_observed','Paid entitlement observed']]]
];
const providers=new Set(['chatgpt','claude','gemini','grok','perplexity','mistral','duckduckgo','huggingchat']);
function qualified(ph,selection={}){
 if(!ph||ph.connected!==true||ph.conversion_environment_schema!==2||!Array.isArray(ph.conversion))return null;
 return ph.conversion.filter(r=>r.environment==='public_build_reported'&&['ios','macos'].includes(r.platform)&&/^\d+$/.test(String(r.build))&&Number.isSafeInteger(r.count)&&r.count>=0&&(!selection.platform||selection.platform==='all'||r.platform===selection.platform)&&(!selection.build||selection.build==='all'||r.platform+' · '+r.build===selection.build)&&(!selection.cohort||selection.cohort==='all'||r.install_cohort===selection.cohort));
}
function count(rows,event){
 if(!rows)return null;
 const matches=rows.filter(r=>r.event===event);
 return matches.length?matches.reduce((s,r)=>s+r.count,0):null;
}
function byProvider(rows){
 const result={};
 for(const r of rows||[]){
  if(!providers.has(r.provider)||!['provider_handoff_succeeded','provider_handoff_failed','response_imported','response_import_failed'].includes(r.event))continue;
  const p=result[r.provider]||(result[r.provider]={});
  p[r.event]=(p[r.event]||0)+r.count;
 }
 return result;
}
if(typeof module!=='undefined')module.exports={qualified,count,byProvider,sections};
if(typeof document==='undefined')return;
const root=document.getElementById('production-telemetry'),status=document.getElementById('pt-status'),body=document.getElementById('pt-metrics'),providerBody=document.getElementById('pt-providers');
if(!root||!body)return;
const platform=document.getElementById('pt-platform'),build=document.getElementById('pt-build'),cohort=document.getElementById('pt-cohort');
let current=null;
function el(tag,value,cls){const n=document.createElement(tag);if(value!==undefined)n.textContent=String(value);if(cls)n.className=cls;return n;}
const display=v=>v===null?'—':v.toLocaleString();
function render(){
 const rows=qualified(current,{platform:platform.value,build:build.value,cohort:cohort.value});
 const ready=current?.production_event_schema===1;
 status.textContent=!rows?'Production-qualified data unavailable.':!rows.length?'No qualifying public-build observations for this selection. This does not establish zero customers.':('Qualified client event observations · '+(current.date_range_start||'unknown')+' to '+(current.date_range_end||'unknown')+' · refreshed '+(current.updated||'unknown')+'.');
 if(!ready)status.textContent+=' The expanded event allowlist has not yet been refreshed; missing metrics remain unavailable.';
 body.replaceChildren();
 for(const [title,metrics] of sections){
  const panel=el('section',undefined,'chart-card'),heading=el('h3',title),grid=el('div',undefined,'stats-grid');
  for(const [event,label] of metrics){
   const tile=el('div',undefined,'stat-card');
   tile.append(el('div',label,'stat-label'),el('div',display(count(rows,event)),'stat-value'),el('div','Observed events','stat-detail'));
   grid.append(tile);
  }
  panel.append(heading,grid);body.append(panel);
 }
 providerBody.replaceChildren();
 const providers=byProvider(rows),entries=Object.entries(providers);
 if(!ready||!entries.length){providerBody.append(el('p','No qualified provider-level outcome observations available.','card-sub'));return;}
 const table=el('table',undefined,'country-table'),head=el('thead'),header=el('tr');
 for(const title of ['AI provider','Successful handoffs','Failed handoffs','Imported responses','Import failures'])header.append(el('th',title));
 head.append(header);table.append(head);
 const tbody=el('tbody');
 for(const [key,val] of entries.sort((a,b)=>a[0].localeCompare(b[0]))){
  const row=el('tr');row.append(el('td',key));
  for(const event of ['provider_handoff_succeeded','provider_handoff_failed','response_imported','response_import_failed'])row.append(el('td',display(val[event]??null)));
  tbody.append(row);
 }
 table.append(tbody);providerBody.append(table);
}
function setData(data){
 current=data;
 const old=build.value;
 build.replaceChildren(el('option','All public builds'));build.firstChild.value='all';
 const keys=[...new Set((qualified(current)||[]).map(r=>r.platform+' · '+r.build))].sort();
 for(const key of keys){const opt=el('option',key);opt.value=key;build.append(opt);}
 if(keys.includes(old))build.value=old;
 render();
}
for(const node of [platform,build,cohort])node.addEventListener('change',render);
window.pgProductionTelemetry={setData};
setData(window.pgPostHogData||null);
})();
