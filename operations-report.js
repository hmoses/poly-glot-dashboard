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
const telemetrySections=[
 ['Reporting coverage','coverage',['source','rows_observed','newest_at'],'Zero qualifying source rows means unavailable coverage, not zero customers.'],
 ['Activation · last 30 days','activation',['platform','cohort','event','installations','median_ms','p95_ms'],'Distinct consented installations and optional timings for public builds.'],
 ['Engagement · last 30 days','engagement',['platform','cohort','event','provider','plan','events','installations'],'Production-qualified provider and workflow observations.'],
 ['Paywall → checkout · observed','ordered_checkout',['platform','cohort','observed_paywall_installations','subsequent_checkout_installations','observed_checkout_percent'],'Ordered client observations within seven days, not a payment conversion.'],
 ['Mature conversion observations · 90 days','native_conversion',['metric','platform','cohort','numerator','denominator','observed_percent'],'First observed open is not an App Store download; trial state is not verified new Apple trial.'],
 ['Checkout outcomes · mature 24-hour window','checkout_outcomes',['platform','mature_checkout_installations','observed_successes','pending','technical_or_rapid_returns','abandonment_proxy','unresolved'],'Explicit abandonment is a proxy; pending and missing are distinct.'],
 ['Restore outcomes · mature 15-minute window','restore_outcomes',['platform','observed_attempts','observed_successes','no_entitlement','failed','unresolved'],'Success means premium access was observed; not new revenue.'],
 ['Mature retention','retention',['platform','retention_day','mature_installations','returned_installations','observed_percent'],'First observed opted-in open cohorts, not all installs or people.'],
 ['Signed Apple production trial chains','apple_observed_trials',['trial_month','observed_trial_chains','observed_later_paid_chains'],'Lower-bound signed paid observations, not exhaustive subscriber counts or matched ASC conversion.'],
 ['Apple acquisition aggregates','asc_acquisition',['report_day','platform','unique_page_views','page_attributed_first_downloads','page_downloads_per_100_unique_views','asc_impression_conversion_percent'],'Matched report scope; missing Apple rows stay unavailable.'],
 ['Apple subscription, MRR and churn','asc_subscription',['report_month','currency','mrr','opening_paid_subscriptions','churned_opening_subscriptions','subscriber_churn_percent','mature_trial_starts','trial_cohort_paid','mature_trial_paid_percent'],'Only imported, authoritative matching Apple aggregates. Never estimate MRR from client events.']
];
function node(tag,text){const el=document.createElement(tag);if(text!==undefined)el.textContent=String(text);return el}
function render(data){
 const selected=data?.schema===1?sections:data?.schema===2&&data.environment==='public_build_reported'?telemetrySections:null;
 if(!selected||!selected.every(([,k,columns])=>Array.isArray(data[k])&&data[k].length<=1000&&data[k].every(row=>row&&typeof row==='object'&&columns.every(col=>row[col]===undefined||row[col]===null||['string','number','boolean'].includes(typeof row[col])))))throw Error('Unsupported report schema');
 report.replaceChildren();
 for(const [title,key,columns,description] of selected){
 const box=node('section'),heading=node('h3',title);box.append(heading);if(description)box.append(node('p',description));
 if(!data[key].length){box.append(node('p','Unavailable — no qualifying observations in this report.'));report.append(box);continue;}
 const wrap=node('div');wrap.style.cssText='overflow-x:auto;max-width:100%';const table=node('table');table.style.cssText='width:100%;border-collapse:collapse;font-size:.84rem';
 const thead=node('thead'),tr=node('tr');for(const col of columns){const th=node('th',col.replaceAll('_',' '));th.style.cssText='text-align:left;padding:8px;border-bottom:1px solid #777';tr.append(th);}thead.append(tr);table.append(thead);
 const body=node('tbody');for(const row of data[key]){const tr=node('tr');for(const col of columns){const v=row&&row[col],td=node('td',typeof v==='string'||typeof v==='number'||typeof v==='boolean'?v:'—');td.style.cssText='padding:8px;border-bottom:1px solid #7774;overflow-wrap:anywhere';tr.append(td);}body.append(tr);}table.append(body);wrap.append(table);box.append(wrap);report.append(box);
 }
 status.textContent='Private report loaded locally · '+String(data.generated_at||'Unknown timestamp');
}
input.addEventListener('change',async()=>{report.replaceChildren();try{const file=input.files?.[0];if(!file||file.size>1048576)throw Error('Select a report under 1 MB');render(JSON.parse(await file.text()));}catch(e){report.replaceChildren();status.textContent='Unable to read the report. Select a compatible private operations or telemetry report JSON.';}});
})();
