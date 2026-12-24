/* Release metadata is independent of the Apple cumulative analytics report. */
(function(root) {
  "use strict";
  const labels={ios:"iPhone & iPad",macos:"macOS"};
  const states={WAITING_FOR_REVIEW:"Waiting for Review",IN_REVIEW:"In Review",PREPARE_FOR_SUBMISSION:"Preparing",PENDING_DEVELOPER_RELEASE:"Pending release",PENDING_APPLE_RELEASE:"Pending Apple release",PROCESSING_FOR_APP_STORE:"Processing",WAITING_FOR_EXPORT_COMPLIANCE:"Export compliance",REJECTED:"Rejected",DEVELOPER_REJECTED:"Developer rejected",METADATA_REJECTED:"Metadata rejected",INVALID_BINARY:"Invalid binary",ACCEPTED:"Accepted",APPROVED:"Approved"};
  const validVersion=v=>typeof v==="string"&&/^\d+(?:\.\d+){0,3}$/.test(v);
  const validBuild=b=>Number.isSafeInteger(Number(b))&&Number(b)>0&&/^\d+$/.test(String(b));
  const stamp=v=>typeof v==="string"?Date.parse(v):NaN;
  const fresh=(t,now)=>Number.isFinite(stamp(t))&&stamp(t)<=now+300000&&now-stamp(t)<=48*3600000;
  const fmt=t=>Number.isFinite(stamp(t))?new Date(t).toLocaleString("en-US",{timeZone:"America/Los_Angeles",month:"short",day:"numeric",year:"numeric",hour:"numeric",minute:"2-digit"})+" PT":"Unavailable";
  function model(evidence,snapshot,now=Date.now()) {
    const rows=Array.isArray(evidence)?evidence:[];
    const asc=snapshot?.schema===1&&snapshot?.source==="app_store_connect"&&Number.isFinite(stamp(snapshot.checked_at))&&stamp(snapshot.checked_at)<=now+300000?snapshot:null;
    return Object.keys(labels).map(platform=>{
      const last=rows.filter(r=>r?.platform===platform&&r.latest_observation===true&&validVersion(r.version)&&validBuild(r.build)&&Number.isFinite(stamp(r.last_verified_at))&&stamp(r.first_verified_at)<=stamp(r.last_verified_at)&&stamp(r.last_verified_at)<=now+300000)
        .sort((a,b)=>stamp(b.last_verified_at)-stamp(a.last_verified_at)||Number(b.build)-Number(a.build))[0];
      const release=asc?.platforms?.[platform]?.public;
      const ascValid=release&&validVersion(release.version)&&validBuild(release.build)&&["READY_FOR_SALE","READY_FOR_DISTRIBUTION"].includes(release.state);
      const ascWins=ascValid&&(!last||stamp(asc.checked_at)>=stamp(last.last_verified_at)&&Number(release.build)>=Number(last.build));
      const current=ascWins?{version:release.version,build:Number(release.build),checked:asc.checked_at,source:"App Store Connect"}:last?{version:last.version,build:Number(last.build),checked:last.last_verified_at,source:"Verified public-build evidence"}:null;
      const pending=ascWins?asc.platforms[platform].pending:null;
      const validPending=pending&&validVersion(pending.version)&&states[pending.state]&&pending.version!==release.version;
      return {platform,label:labels[platform],current,isFresh:current?fresh(current.checked,now):false,
        pending:validPending?{version:pending.version,build:validBuild(pending.build)?Number(pending.build):null,state:states[pending.state],checked:asc.checked_at,fresh:fresh(asc.checked_at,now)}:null,
        reviewChecked:ascWins?asc.checked_at:null};
    });
  }
  async function load() {
    const read=async path=>{try{const response=await fetch(path+"?t="+Date.now(),{cache:"no-store"});return response.ok?await response.json():null;}catch(_){return null;}};
    const [evidence,snapshot]=await Promise.all([read("data/public_build_evidence.json"),read("data/release-status.json")]);
    const grid=document.getElementById("version-grid"),status=document.getElementById("release-status-freshness");
    if(!grid||!status)return;
    const items=model(evidence,snapshot);
    grid.replaceChildren();
    function node(tag,cls,content){const el=document.createElement(tag);el.className=cls;el.textContent=content;return el;}
    for(const item of items){
      const card=node("article","version-card release-card "+item.platform,"");
      card.append(node("h3","version-platform",item.label));
      if(item.current){
        const row=node("div","release-primary","");
        row.append(node("div","version-number","v"+item.current.version),node("span","version-state "+(item.isFresh?"state-ready":"state-waiting"),item.isFresh?"Verified released":"Historical release"));
        card.append(row,node("div","release-build","Build "+item.current.build),node("div","version-meta","Verified "+fmt(item.current.checked)),node("div","version-meta release-source",item.current.source));
      }else{
        card.append(node("div","version-number","Unavailable"),node("div","version-meta","No verified public release evidence."));
      }
      const review=node("div","release-review","");
      if(item.pending){
        review.append(node("div","release-review-label",item.pending.fresh?"Next version":"Last observed next version"),node("div","release-review-version","v"+item.pending.version+(item.pending.build?" · build "+item.pending.build:" · build unavailable")),node("div","version-state state-review",item.pending.state),node("div","version-meta","Checked "+fmt(item.pending.checked)));
      }else{
        review.append(node("div","release-review-label","Review status"),node("div","version-meta",item.reviewChecked&&fresh(item.reviewChecked,Date.now())?"No pending version at last check.":"Not currently verified."));
      }
      card.append(review);
      grid.append(card);
    }
    status.textContent=items.every(i=>i.reviewChecked&&fresh(i.reviewChecked,Date.now()))?"Release metadata checked independently of analytics.":"Public versions use the latest verified build evidence. App Review status requires a fresh App Store Connect check.";
  }
  if(typeof module!=="undefined"&&module.exports)module.exports={model,fresh};
  if(typeof document!=="undefined"){
    root.pgReleaseStatus={load};
    load();
    setInterval(()=>{if(!document.hidden)load();},300000);
    document.addEventListener("visibilitychange",()=>{if(!document.hidden)load();});
  }
})(typeof window!=="undefined"?window:globalThis);
