(function(root){
'use strict';
const integer=v=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0?v:null;
const storedInteger=v=>{if(typeof v==='string'&&/^\d+$/.test(v))return integer(Number(v));return integer(v);};
const normalized=v=>typeof v==='string'?v.trim().replace(/\s+/g,' ').toLowerCase():'';
const fmt=v=>v===null?'—':v.toLocaleString();
const own=(o,k)=>!!o&&Object.prototype.hasOwnProperty.call(o,k);
const validDay=v=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v);
const knownSources=new Set(['app store search','app store browse','app referrer','web referrer','institutional purchase']);
const reportDate=rows=>{const dates=Object.keys(rows||{}).filter(validDay).sort();return dates.at(-1)||null;};
function acquisition(data){
 const summary=data?.summary||{}, downloads=data?.downloads_by_type||{}, expected=integer(downloads['First-time download']);
 const impressions=integer(summary.total_impressions), views=integer(summary.total_page_views);
 const observedImpressions=Object.keys(data?.impressions_by_date||{}).length>0?impressions:null;
 const observedViews=Object.keys(data?.page_views_by_date||{}).length>0?views:null;
 const rows=Array.isArray(data?.raw_downloads)?data.raw_downloads.filter(r=>r&&r['Download Type']==='First-time download'):null;
 let unknown=null,attributed=null;
 if(expected!==null&&rows?.length){
  let total=0,matched=0,unattributed=0,valid=true;
  for(const row of rows){
   const count=storedInteger(row.Counts);
   if(count===null||!Number.isSafeInteger(total+count)){valid=false;break;}
   total+=count;
   if(knownSources.has(normalized(row['Source Type'])))matched+=count;else unattributed+=count;
  }
  if(valid&&total===expected){unknown=unattributed;attributed=matched;}
 }
 return {impressions:observedImpressions,pageViews:observedViews,firstTime:expected,attributed,unknown,
  period:{start:validDay(summary.date_range_start)?summary.date_range_start:null,end:validDay(summary.date_range_end)?summary.date_range_end:null},
  last:{impressions:reportDate(data?.impressions_by_date),pageViews:reportDate(data?.page_views_by_date),downloads:reportDate(data?.downloads_by_date)}};
}
// Analytics Reports event subtypes, not Sales & Trends transaction IDs or StoreKit observations.
// Missing categories remain unavailable, even when other subscription event types were reported.
const categories={
 trialStarts:['free trial starts','free trial start activation'],
 convertedFromTrial:['full price from free trial','contingent price from free trial'],
 paidStartsOrReactivations:['full price subscription starts','contingent price subscription starts'],
 paidOfferStarts:['paid offer starts']
};
function subscription(data){
 const sub=data?.subscriptions||{},byType=sub.events_by_type||{};
 const total=integer(sub.total_events);
 const entries=Object.entries(byType);
 const sums=Object.create(null);
 let tally=0,valid=total!==null&&entries.length>0;
 for(const [label,raw] of entries){
  const count=integer(raw),key=normalized(label);
  if(count===null||!key||!Number.isSafeInteger(tally+count)){valid=false;break;}
  tally+=count;
  sums[key]=(sums[key]||0)+count;
 }
 const lastEvent=reportDate(sub.events_by_date);
 const dates=Object.entries(sub.events_by_date||{});
 let dateTally=0,validDates=dates.length>0;
 for(const [day,raw] of dates){
  const count=integer(raw);
  if(!validDay(day)||count===null||!Number.isSafeInteger(dateTally+count)){validDates=false;break;}
  dateTally+=count;
 }
 const eventEvidence=valid&&tally===total&&validDates&&dateTally===total&&!!lastEvent;
 const result={totalEvents:eventEvidence?total:null,lastEvent};
 for(const [key,labels] of Object.entries(categories)){
  const matches=labels.filter(label=>own(sums,label));
  result[key]=eventEvidence&&matches.length?matches.reduce((n,k)=>n+sums[k],0):null;
 }
 // Legacy State rows are not a paid-state proof. Accept the current Apple metric
 // summary only when the fetcher has validated dated rows by the documented type.
 const states=sub.reported_state_metrics;
 result.stateDate=validDay(sub.state_report_date)?sub.state_report_date:null;
 const dated=sub.state_report_available===true&&result.stateDate!==null&&states&&states.schema===1;
 result.activePaid=dated?integer(states.paid):null;
 result.activeTrials=dated?integer(states.freeTrial):null;
 // No matched cohort is present in the public aggregate. Never divide starts by
 // conversion-event dates; the private authoritative cohort import is separate.
 result.matureTrialPaidRate=null;
 return result;
}
// Keep historical totals intact and select newer independently dated subscription
// evidence. Never add historical and rolling aggregates or fill missing categories
// with older values. The recent file contains no raw or private subscriber records.
function withRecentSubscription(data,health){
 const recent=health?.subscriptions;
 if(health?.schema!==1||health?.access!=='verified'||recent?.schema!==1||recent.scope!=='recent_ongoing'||!Number.isFinite(Date.parse(recent.checked_at)))return data;
 const historical=data?.subscriptions||{},prev=subscription(data),next=subscription({subscriptions:recent});
 const out={...historical};
 let changed=false;
 if(next.totalEvents!==null&&(!prev.lastEvent||prev.totalEvents===null||next.lastEvent>prev.lastEvent)){
  Object.assign(out,{total_events:recent.total_events,events_by_type:recent.events_by_type,events_by_date:recent.events_by_date,
   events_by_country:{},raw_events:[],churn:{available:false},event_scope:'recent_ongoing'});
  changed=true;
 }
 if(next.stateDate&&(!prev.stateDate||next.stateDate>prev.stateDate||
      (next.stateDate===prev.stateDate&&historical.state_report_available!==true))){
  Object.assign(out,{state_report_date:recent.state_report_date,state_report_available:recent.state_report_available,
   reported_state_metrics:recent.reported_state_metrics,active_by_plan:recent.active_by_plan||{},raw_state:[],
   state_scope:'recent_ongoing'});
  changed=true;
 }
 return changed?{...data,subscriptions:out}:data;
}
function renderApple(data){
 const a=acquisition(data),s=subscription(data),sub=data?.subscriptions||{};
 const write=(id,v)=>{const element=document.getElementById(id);if(element)element.textContent=String(v);};
 for(const [id,v] of Object.entries({
  'fe-impressions':a.impressions,'fe-pageviews':a.pageViews,'fe-downloads':a.firstTime,'fe-known-source':a.attributed,'fe-unknown-source':a.unknown,
  'fe-trial-starts':s.trialStarts,'fe-trial-converted':s.convertedFromTrial,'fe-paid-starts':s.paidStartsOrReactivations,
  'fe-paid-offers':s.paidOfferStarts,'fe-active-paid':s.activePaid,'fe-active-trials':s.activeTrials
 }))write(id,fmt(v));
 write('fe-acquisition-scope',a.period.start&&a.period.end?'Historical Apple snapshot '+a.period.start+' to '+a.period.end+
  ' · Last impression '+(a.last.impressions||'unavailable')+' · Last product-page view '+(a.last.pageViews||'unavailable')+
  ' · Last download '+(a.last.downloads||'unavailable')+'. Recent-only report windows shown above are separate, never added.':'Historical Apple report scope unavailable.');
 write('fe-subscription-scope',s.totalEvents===null?'No reconciled, dated subscription event rows available. Missing data does not establish zero sales.':(sub.event_scope==='recent_ongoing'?'Recent available Apple subscription events (not lifetime) · ':'Apple subscription events · ')+'Last recorded event '+s.lastEvent+'. These are lifecycle event totals, not matched trial cohorts or unique customers.');
 write('fe-state-scope',s.stateDate&& (s.activePaid!==null||s.activeTrials!==null)?'Apple subscription-state snapshot: '+s.stateDate+'. State metrics describe subscriptions, not people.':'Dated, classified Apple subscription-state rows unavailable.');
 // Existing cards retain stable IDs but must never imply a conversion rate or revenue estimate.
 write('stat-subs',fmt(s.totalEvents));write('stat-subs-detail',(sub.event_scope==='recent_ongoing'?'Recent Apple lifecycle events (not lifetime)':'Apple subscription lifecycle events')+'; not active subscriptions');
 write('stat-sub-events',fmt(s.totalEvents));write('stat-sub-events-detail',s.totalEvents===null?'No dated, reconciled Apple event rows; not proof of zero subscriptions':(sub.event_scope==='recent_ongoing'?'Recent-only Apple lifecycle events (not lifetime)':'Apple lifecycle event occurrences (including cancellation and renewal)'));
 write('stat-sub-active',fmt(s.activePaid));write('stat-sub-active-detail',s.activePaid===null?'Paid-state metric unavailable':'Apple paid-state observations, '+s.stateDate);
 write('stat-sub-revenue','—');write('stat-sub-revenue-detail','Authoritative financial/MRR data only in Private Operations; not estimated from event counts');
 write('stat-purchases',Array.isArray(data?.raw_purchases)&&data.raw_purchases.length?fmt(integer(data.summary?.total_purchases)):'—');
 write('stat-funnel-subs',fmt(s.convertedFromTrial));
 write('stat-conversion','—');write('stat-convrate','—');
 return {acquisition:a,subscription:s};
}
const api={acquisition,subscription,withRecentSubscription,renderApple};
if(typeof module!=='undefined'&&module.exports)module.exports=api;
if(root)root.pgFunnelEvidence=api;
})(typeof window!=='undefined'?window:null);
