const test=require('node:test'),assert=require('node:assert/strict');
const http=require('node:http'),fs=require('node:fs'),path=require('node:path');
const {chromium,webkit}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const root=path.resolve(__dirname,'..');
const base=require('../data/analytics.json');
const production=require('../production-telemetry.js');
const evidence=require('../funnel-evidence.js');
const phActual=require('../data/posthog.json');
const healthActual=require('../data/asc-report-health.json');
function fixturePH(){
 const rows=[
  {event:'app_opened',count:4},{event:'first_prompt_entered',count:3},{event:'first_provider_handoff',count:2},
  {event:'first_response_imported',count:2},{event:'first_comparison_completed',count:1},{event:'app_returned',count:2},
  {event:'checkout_requested',count:2},{event:'purchase_success',count:1},{event:'trial_started',count:1},
  {event:'restore_succeeded',count:1}
 ].map(r=>({...r,environment:'public_build_reported',platform:'ios',build:'1260',provider:'unknown',plan:'monthly',install_cohort:'new_or_unknown'}));
 rows.push({...rows[4],environment:'sandbox',count:900});
 return {connected:true,conversion_environment_schema:2,conversion_cohort_schema:1,production_event_schema:1,conversion:rows,
  events:rows.reduce((out,r)=>(out[r.event]=(out[r.event]||0)+r.count,out),{}),date_range_start:'2026-12-22',date_range_end:'2026-12-24',updated:'2026-12-25T00:00:00Z'};
}
const sampleApple={...base,subscriptions:{...base.subscriptions,
 total_events:24,events_by_type:{'Free Trial Starts':5,'Full Price from Free Trial':2,'Contingent Price from Free Trial':1,'Full Price Subscription Starts':4,'Paid Offer Starts':1,Renew:8,Cancel:3},
 events_by_date:{'2026-12-22':24},total_revenue_estimate:999999,state_report_available:true,state_report_date:'2026-12-22',reported_state_metrics:{schema:1,paid:4,freeTrial:2}}};
let overrides={};
let server,origin;
test.before(async()=>{
 server=http.createServer((req,res)=>{
  const pathname=new URL(req.url,'http://127.0.0.1').pathname;
  if(Object.hasOwn(overrides,pathname)){res.setHeader('Content-Type','application/json');return res.end(JSON.stringify(overrides[pathname]));}
  const name=pathname==='/'?'index.html':pathname.slice(1);
  const file=path.resolve(root,name);
  if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.statusCode=404;return res.end();}
  const types={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.json':'application/json'};
  res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');fs.createReadStream(file).pipe(res);
 });
 await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve)});
 origin='http://127.0.0.1:'+server.address().port;
});
test.after(async()=>{if(server)await new Promise(r=>server.close(r))});
const fmt=n=>n===null?'—':Number(n).toLocaleString('en-US');
async function open(page){
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>r.request().url().startsWith(origin+'/')?r.continue():r.abort());
 await page.goto(origin+'/',{waitUntil:'load'});
 await page.waitForFunction(()=>document.getElementById('load-status').style.display==='none'||document.getElementById('load-status').textContent.includes('error:'),{timeout:15000});
 assert.equal(await page.locator('#load-status').evaluate(n=>n.style.display),'none',await page.locator('#load-status').textContent());
 await page.waitForFunction(()=>!document.getElementById('ph-connect-status').textContent.startsWith('Checking'));
 assert.deepEqual(errors,[]);
 const bounds=await page.locator('#funnel-evidence .container').evaluate(n=>({left:n.getBoundingClientRect().left,right:n.getBoundingClientRect().right,width:innerWidth}));
 assert.ok(bounds.left>=-1&&bounds.right<=bounds.width+1,JSON.stringify(bounds));
}
async function eq(page,id,v){assert.equal((await page.locator('#'+id).textContent()).trim(),v,id)}
for(const [name,engine] of [['chromium',chromium],['webkit',webkit]])test(name+' actual saved source and synthetic failure/positive paths',async()=>{
 const browser=await engine.launch({headless:true});
 try{
  for(const width of [390,1440]){
   overrides={};let page=await browser.newPage({viewport:{width,height:844},locale:'en-US'});await open(page);
   const a=evidence.acquisition(base);
   await eq(page,'fe-downloads',fmt(a.firstTime));await eq(page,'fe-known-source',fmt(a.attributed));await eq(page,'fe-unknown-source',fmt(a.unknown));
   assert.match(await page.locator('#fe-acquisition-scope').textContent(),new RegExp(a.period.end));
   const s=evidence.subscription(evidence.withRecentSubscription(base,healthActual));
   if(evidence.withRecentSubscription(base,healthActual).subscriptions.event_scope==='recent_ongoing'){
    await eq(page,'fe-active-trials',fmt(s.activeTrials));await eq(page,'fe-active-paid',fmt(s.activePaid));
    assert.match(await page.locator('#fe-subscription-scope').textContent(),/not lifetime/);
   }
   await eq(page,'fe-trial-starts',fmt(s.trialStarts));await eq(page,'stat-funnel-subs',fmt(s.convertedFromTrial));await eq(page,'stat-conversion','—');await eq(page,'stat-convrate','—');await eq(page,'stat-sub-revenue','—');
   const rows=production.qualified(phActual);await eq(page,'ph-first-comparison',fmt(production.count(rows,'first_comparison_completed')));
   assert.equal(await page.locator('#fe-mature-rate').textContent(),'—');
   await page.close();
   overrides={'/data/analytics.json':sampleApple,'/data/posthog.json':fixturePH(),'/data/asc-report-health.json':{...healthActual,subscriptions:null}};
   page=await browser.newPage({viewport:{width,height:844},locale:'en-US'});await open(page);
   await eq(page,'fe-trial-starts','5');await eq(page,'fe-trial-converted','3');await eq(page,'fe-paid-starts','4');await eq(page,'fe-paid-offers','1');
   await eq(page,'fe-active-paid','4');await eq(page,'fe-active-trials','2');await eq(page,'stat-funnel-subs','3');await eq(page,'fe-mature-rate','—');await eq(page,'stat-sub-revenue','—');
   await eq(page,'ph-first-comparison','1');await eq(page,'ph-conversion-requests','2');await eq(page,'ph-conversion-rate','—');
   assert.match(await page.locator('#ph-funnel-bars').textContent(),/First prompt entered/);
   assert.match(await page.locator('#pt-metrics').textContent(),/First successful comparison completed/);
   await page.selectOption('#pt-platform','macos');assert.match(await page.locator('#pt-status').textContent(),/does not establish zero customers/);
   await page.selectOption('#ph-conversion-env','sandbox');assert.match(await page.locator('#ph-conversion-status').textContent(),/Diagnostic event report/);
   await page.close();
  }
  const broken=fixturePH();broken.events.first_comparison_completed+=1;
  overrides={'/data/analytics.json':sampleApple,'/data/posthog.json':broken,'/data/asc-report-health.json':{...healthActual,subscriptions:null}};
  const page=await browser.newPage({viewport:{width:390,height:844}});await open(page);
  await eq(page,'ph-first-comparison','—');await eq(page,'ph-conversion-requests','—');assert.match(await page.locator('#ph-conversion-status').textContent(),/do not reconcile/);assert.match(await page.locator('#pt-status').textContent(),/unavailable/);
  await page.close();
 }finally{await browser.close()}
});
