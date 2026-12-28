const test=require('node:test'),assert=require('node:assert/strict');
const {acquisition,subscription,withRecentSubscription}=require('../funnel-evidence.js');
const snapshot=require('../data/analytics.json');
const row=(source,count,type='First-time download')=>({'Source Type':source,Counts:count,'Download Type':type});
const model={summary:{total_impressions:1000,total_page_views:450,date_range_start:'2026-09-18',date_range_end:'2026-12-24'},impressions_by_date:{'2026-12-22':1000},page_views_by_date:{'2026-12-23':450},downloads_by_date:{'2026-12-21':9},downloads_by_type:{'First-time download':6,'Redownload':3},raw_downloads:[row('App Store search','4'),row('Unavailable','1'),row('',1),row('Web referrer',3,'Redownload'),row('App Store browse',50,'Auto-update')]};
test('first-time downloads reconcile source attribution independently of redownloads and impression events',()=>{
 const a=acquisition(model);
 assert.equal(a.firstTime,6);assert.equal(a.attributed,4);assert.equal(a.unknown,2);
 assert.equal(a.impressions,1000);assert.equal(a.pageViews,450);
 assert.equal(a.last.downloads,'2026-12-21');assert.equal(a.last.pageViews,'2026-12-23');
 assert.equal(a.period.end,'2026-12-24');
 assert.ok(!Object.keys(a).some(k=>/rate|conversion/i.test(k)));
});
test('no data and incomplete/invalid attribution do not become zero or attributed direct',()=>{
 assert.deepEqual(acquisition({}).firstTime,null);
 assert.equal(acquisition({summary:{total_impressions:0,total_page_views:0}}).impressions,null);
 for(const raw_downloads of [null,[],[row('App Store search',5)],[row('App Store search',6.1)],[row('App Store search',-1)]]){
  const a=acquisition({...model,raw_downloads});assert.equal(a.attributed,null);assert.equal(a.unknown,null);
 }
 const a=acquisition({...model,raw_downloads:[row('Mystery future source',6)]});assert.equal(a.unknown,6);assert.equal(a.attributed,0);
 const b=acquisition({...model,raw_downloads:[row('Web referrer',6)]});assert.equal(b.unknown,0);assert.equal(b.attributed,6);
});
test('Apple trial starts, paid transitions and paid starts use distinct exact event types, never events / trial starts',()=>{
 const data={subscriptions:{total_events:24,events_by_type:{'Free Trial Starts':5,'Full Price from Free Trial':2,'Contingent Price from Free Trial':1,'Full Price Subscription Starts':4,'Contingent Price Subscription Starts':1,'Paid Offer Starts':1,Renew:7,Cancel:3},events_by_date:{'2026-12-22':24}}};
 const s=subscription(data);
 assert.equal(s.totalEvents,24);assert.equal(s.trialStarts,5);assert.equal(s.convertedFromTrial,3);
 assert.equal(s.paidStartsOrReactivations,5);assert.equal(s.paidOfferStarts,1);assert.equal(s.matureTrialPaidRate,null);
 for(const x of [{...data.subscriptions,total_events:99},{...data.subscriptions,events_by_date:{}},{...data.subscriptions,events_by_date:{'2026-12-22':23}},{...data.subscriptions,events_by_type:{}},{...data.subscriptions,events_by_type:{'Free Trial Starts':-1}}]){
  const m=subscription({subscriptions:x});assert.equal(m.totalEvents,null);assert.equal(m.convertedFromTrial,null);
 }
});
test('ambiguous legacy events and entitlement state do not become paid/trial events',()=>{
 const m=subscription({subscriptions:{total_events:10,events_by_type:{Subscribe:4,Renew:5,Cancel:1},events_by_date:{'2026-12-22':10},total_active:22,state_report_available:true,state_report_date:'2026-12-22'}});
 assert.equal(m.totalEvents,10);assert.equal(m.trialStarts,null);assert.equal(m.paidStartsOrReactivations,null);assert.equal(m.activePaid,null);
 assert.equal(m.matureTrialPaidRate,null);
 const s=subscription({subscriptions:{state_report_available:true,state_report_date:'2026-12-22',reported_state_metrics:{schema:1,paid:3,freeTrial:0}}});
 assert.equal(s.activePaid,3);assert.equal(s.activeTrials,0);assert.equal(s.totalEvents,null);
});
test('public saved snapshot: retain exact historical scope; no made-up current/recent aggregate or sales',()=>{
 const a=acquisition(snapshot),s=subscription(snapshot);
 assert.equal(a.firstTime,snapshot.downloads_by_type['First-time download']);
 assert.equal(a.attributed+a.unknown,a.firstTime);
 assert.equal(a.period.end,snapshot.summary.date_range_end);
 assert.equal(s.matureTrialPaidRate,null);
 if(!Object.keys(snapshot.subscriptions.events_by_type||{}).length){assert.equal(s.totalEvents,null);assert.equal(s.paidStartsOrReactivations,null);assert.equal(s.trialStarts,null);}
});

test('live Apple report alias: one active trial, no observed paid category',()=>{
 const recent={schema:1,checked_at:'2026-12-28T14:00:00Z',scope:'recent_ongoing',total_events:1,events_by_type:{'Free trial start activation':1},events_by_date:{'2026-12-27':1},state_report_date:'2026-12-27',state_report_available:true,reported_state_metrics:{schema:1,paid:null,freeTrial:1},active_by_plan:{'Pro Monthly':1}};
 const health={schema:1,access:'verified',subscriptions:recent};
 const historical={...snapshot,subscriptions:{...snapshot.subscriptions,total_events:5,events_by_type:{'Free Trial Starts':5},events_by_date:{'2026-12-22':5},state_report_date:'2026-12-22',state_report_available:true,reported_state_metrics:{schema:1,paid:4,freeTrial:2}}};
 const merged=withRecentSubscription(historical,health);
 const r=subscription(merged);
 assert.equal(r.totalEvents,1);assert.equal(r.trialStarts,1);assert.equal(r.activeTrials,1);
 assert.equal(r.activePaid,null);assert.equal(r.convertedFromTrial,null);assert.equal(r.matureTrialPaidRate,null);
 assert.equal(merged.subscriptions.event_scope,'recent_ongoing');
 assert.equal(historical.subscriptions.total_events,5);
 assert.equal(merged.summary,historical.summary);assert.equal(merged.subscriptions.plans,historical.subscriptions.plans);
 assert.equal(withRecentSubscription(historical,{...health,access:'invalid'}),historical);
 const later={...historical,subscriptions:{...historical.subscriptions,events_by_date:{'2026-12-28':5},state_report_date:'2026-12-28'}};
 assert.equal(withRecentSubscription(later,health),later);
 const stale={...health,subscriptions:{...recent,state_report_available:false,reported_state_metrics:{schema:1,paid:null,freeTrial:null}}};
 assert.equal(subscription(withRecentSubscription(historical,stale)).activePaid,null);
});
