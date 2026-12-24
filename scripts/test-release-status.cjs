const test=require("node:test"),assert=require("node:assert/strict");
const {model}=require("../release-status.js");
const now=Date.parse("2026-12-24T13:00:00Z");
const evidence=[
 {platform:"ios",version:"1.1.20",build:1106,first_verified_at:"2026-12-14T00:00:00Z",last_verified_at:"2026-12-16T23:09:00Z",latest_observation:true},
 {platform:"ios",version:"1.1.22",build:1211,first_verified_at:"2026-12-24T01:38:00Z",last_verified_at:"2026-12-24T01:38:00Z",latest_observation:true},
 {platform:"macos",version:"3.15",build:1105,first_verified_at:"2026-12-14T00:00:00Z",last_verified_at:"2026-12-24T01:38:00Z",latest_observation:true},
 {platform:"ios",version:"9.9",build:9999,first_verified_at:"2026-12-24T01:38:00Z",last_verified_at:"2026-12-24T01:38:00Z",latest_observation:false}];
const checked="2026-12-24T12:00:00Z";
const snapshot={schema:1,source:"app_store_connect",checked_at:checked,platforms:{ios:{public:{version:"1.1.23",build:1230,state:"READY_FOR_DISTRIBUTION"},pending:{version:"1.1.24",build:1231,state:"WAITING_FOR_REVIEW"}},macos:{public:{version:"3.15",build:1105,state:"READY_FOR_SALE"},pending:null}}};
test("select most recently verified evidence, never historical analytics versions",()=>{
 const m=model(evidence,null,now);assert.equal(m[0].current.version,"1.1.22");assert.equal(m[0].current.build,1211);assert.equal(m[1].current.build,1105);assert.equal(m[0].pending,null);assert.equal(m[0].isFresh,true);
});
test("use fresh authenticated build and separate pending state",()=>{
 const m=model(evidence,snapshot,now);assert.equal(m[0].current.build,1230);assert.equal(m[0].pending.build,1231);assert.equal(m[0].pending.state,"Waiting for Review");assert.equal(m[1].pending,null);assert.equal(m[1].reviewChecked,checked);
});
test("stale ASC does not override newer release evidence or infer pending status",()=>{
 const m=model(evidence,{...snapshot,checked_at:"2026-12-20T12:00:00Z"},now);assert.equal(m[0].current.build,1211);assert.equal(m[0].pending,null);assert.equal(m[0].reviewChecked,null);
});
test("older build cannot overwrite newer verified release",()=>{
 const s=structuredClone(snapshot);s.platforms.ios.public.build=1000;assert.equal(model(evidence,s,now)[0].current.build,1211);
});
test("old evidence and old pending stay visibly historical",()=>{
 const m=model(evidence,snapshot,now+3*86400000);assert.equal(m[0].isFresh,false);assert.equal(m[0].pending.fresh,false);
});
test("missing or malformed evidence remains unavailable",()=>{
 assert.equal(model([],null,now)[0].current,null);assert.equal(model([{...evidence[0],version:"<script>"}],null,now)[0].current,null);
});
