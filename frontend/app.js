const $ = id => document.getElementById(id);
const langNames = {en:"English",hi:"Hindi",pa:"Punjabi"};
let villages = [], farmer = null, assessment = null, historyRequest = 0;
async function api(path, body) {
  const r = await fetch(path, body === undefined ? {} : {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const data = await r.json();
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed (" + r.status + ")");
  return data;
}
function options(id, items) {
  $(id).replaceChildren(...items.map(([value,label]) => {const o=document.createElement("option");o.value=value;o.textContent=label;return o;}));
}
function fail(e) { $("error").textContent=e.message; }
async function run(button, task) {
  $("error").textContent=""; button.disabled=true;
  try { await task(); } catch(e) { fail(e); } finally { button.disabled=false; }
}
function node(tag, text, cls) { const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;return el; }
function village() { return villages.find(v=>v.id===$("village").value); }
function coords() { const v=village(); $("coordinates").textContent=v ? v.latitude + ", " + v.longitude : ""; }
function profile() { return {village_id:$("village").value,crop:$("crop").value,growth_stage:$("stage").value,language:$("language").value}; }
function clearAssessment() { assessment=null; $("advisory").hidden=true; $("assessment").className="empty"; $("assessment").textContent="Calculate a new assessment."; }
function showWeather(w) {
  const box=$("weather");box.className="";box.replaceChildren();
  box.append(node("span",w.data_type==="simulated"?"SIMULATED WEATHER": "Open-Meteo forecast","tag " + (w.data_type==="simulated"?"sim":"")));
  box.append(node("p",w.village_name + " · Retrieved " + w.retrieved_at,"muted"));
  const h=w.hourly[0]||{}, d=w.daily[0]||{};
  const metrics=node("div","","metrics");
  for (const [label,value,unit] of [["Temperature",h.temperature_2m,"°C"],["Daily minimum",d.temperature_2m_min,"°C"],["Humidity",h.relative_humidity_2m,"%"],["Wind",h.wind_speed_10m,"km/h"],["Cloud cover",h.cloud_cover,"%"],["Dew point",h.dew_point_2m,"°C"]]) {
    const m=node("div",label,"metric");m.append(node("strong",value==null?"Unavailable":value+" "+unit));metrics.append(m);
  }
  box.append(metrics,node("p","First hourly timestamp: " + (h.time||"Unavailable"),"muted"));
}
function advisory(code) {
  $("language").value=code; $("message").textContent=assessment.advisories[code]||"Translation unavailable.";
  $("tabs").replaceChildren(...Object.keys(langNames).map(c=>{const b=node("button",langNames[c],"secondary "+(c===code?"active":""));b.type="button";b.onclick=()=>changeLanguage(c);return b;}));
  $("audio").pause();$("audio").hidden=true;$("audio").removeAttribute("src");$("voiceStatus").textContent="";
  if(code==="pa")$("voiceStatus").textContent="Punjabi Polly audio is unavailable. Browser voice depends on installed voices.";
}
function changeLanguage(code) {
  $("language").value=code;if(assessment?.status==="ok")advisory(code);
  history().catch(fail);
}
function showAssessment(a) {
  if(a.weather)showWeather(a.weather);
  else {$("weather").className="empty";$("weather").textContent="Assessment weather snapshot unavailable.";}
  assessment=a;const box=$("assessment");box.className="";box.replaceChildren();
  box.append(node("span",a.simulated?"SIMULATED WEATHER":a.data_type+" · "+a.weather_source,"tag "+(a.simulated?"sim":"")));
  box.append(node("h3",a.risk_score==null?"Score unavailable":a.risk_score+" / 100 · "+a.risk_category));
  const villageScore = a.result?.village_risk?.score;
  box.append(node("p","Village score: "+(villageScore??"Unavailable")+" · Personalized crop score: "+(a.risk_score??"Unavailable")+" · "+a.crop+" · "+a.growth_stage,"muted"));
  box.append(node("p","Record: "+(a.observation_or_forecast||"forecast")+" · Source: "+a.weather_source+" · Retrieved "+a.weather_retrieved_at+(a.simulated?" · simulated data, not a live forecast":""),"muted"));
  if(a.result.demo_notice)box.append(node("p",a.result.demo_notice,"notice"));
  $("advisory").hidden=a.status!=="ok";if(a.status==="ok")advisory($("language").value);
  $("smsStatus").textContent="";
}
async function history() {
  const request=++historyRequest;const rows=await api("/api/alerts");if(request!==historyRequest)return;
  const box=$("history");box.className="";box.replaceChildren();
  const seen=new Set();
  for(const a of rows.sort((a,b)=>b.created_at.localeCompare(a.created_at))) {
    if(seen.has(a.assessment_id))continue;seen.add(a.assessment_id);
    const e=node("details","","entry"), summary=node("summary",(villages.find(v=>v.id===a.village_id)?.name||a.village_id)+" · "+a.crop+" · "+(a.risk_category||"Unavailable"));
    const chosen=rows.find(x=>x.assessment_id===a.assessment_id&&x.language===$("language").value)||a;
    e.append(summary,node("div",(a.simulated?"SIMULATED · ":"")+a.created_at,"muted"),node("p",chosen.message));box.append(e);
  }
  if(!seen.size)box.append(node("p","No alerts yet.","muted"));
}
$("village").onchange=()=>{coords();clearAssessment();$("weather").className="empty";$("weather").textContent="Retrieve weather for this village.";};
for(const id of ["crop","stage"])$(id).onchange=clearAssessment;
$("language").onchange=()=>changeLanguage($("language").value);
$("profile").onsubmit=e=>{e.preventDefault();run(e.submitter,async()=>{
  farmer=await api("/api/farmers",{...profile(),name:$("name").value,phone:$("phone").value||null,sms_consent:$("consent").checked});
  clearAssessment();$("profileStatus").textContent="Registered: "+farmer.name;
});};
$("weatherBtn").onclick=e=>run(e.currentTarget,async()=>{
  const w=await api("/api/weather/"+$("village").value);clearAssessment();showWeather(w);
});
$("assessBtn").onclick=e=>run(e.currentTarget,async()=>{
  const p=profile();if(!farmer||farmer.village_id!==p.village_id||farmer.crop!==p.crop)throw new Error("Register the selected farmer, village and crop first.");
  const a=await api("/api/assessments",{...p,farmer_id:farmer.id});showAssessment(a);await history();
});
$("voiceBtn").onclick=e=>run(e.currentTarget,async()=>{
  const language=$("language").value;
  const r=await api("/api/voice",{text:assessment.advisories[language],language});
  $("voiceStatus").textContent=r.detail||r.status;
  if(r.audio_base64){$("audio").src="data:"+r.mime_type+";base64,"+r.audio_base64;$("audio").hidden=false;}
});
$("demoVoice").onclick=()=>{
  const language=$("language").value;
  if(!("speechSynthesis" in window)){ $("voiceStatus").textContent="Browser speech is unavailable.";return; }
  const u=new SpeechSynthesisUtterance(assessment.advisories[language]);u.lang={en:"en-IN",hi:"hi-IN",pa:"pa-IN"}[language];
  const voice=speechSynthesis.getVoices().find(v=>v.lang.toLowerCase().startsWith(language));
  if(!voice){$("voiceStatus").textContent="No matching browser voice is installed.";return;}
  u.voice=voice;speechSynthesis.cancel();speechSynthesis.speak(u);$("voiceStatus").textContent="Playing browser demo voice.";
};
$("smsBtn").onclick=e=>run(e.currentTarget,async()=>{
  const language=$("language").value;
  const alerts=await api("/api/alerts");const a=alerts.find(x=>x.assessment_id===assessment.id&&x.language===language);
  if(!a)throw new Error("Alert not found.");
  if(!confirm("Request SMS for this consenting farmer? This may send a real message when AWS SMS is enabled."))return;
  const r=await api("/api/alerts/"+a.id+"/sms",{farmer_id:farmer.id});$("smsStatus").textContent=r.status+" · "+r.delivery+" · "+(r.detail||"");
});
$("historyBtn").onclick=e=>run(e.currentTarget,history);
$("feedback").onsubmit=e=>{e.preventDefault();run(e.submitter,async()=>{
  await api("/api/feedback",{farmer_id:farmer?.id||null,rating:Number($("rating").value),comment:$("comment").value});
  $("feedbackStatus").textContent="Feedback saved.";
});};
(async()=>{try{
  const [config,opts,status]=await Promise.all([api("/api/config"),api("/api/options"),api("/api/status")]);villages=config.villages;
  $("modeStatus").textContent = "Weather " + status.weather_mode + " · Storage " + status.storage + " · Polly " + status.polly + " · SMS " + status.sns;
  options("village",villages.map(v=>[v.id,v.name]));options("crop",config.crops.map(c=>[c,c]));
  options("stage",opts.growth_stages.map(s=>[s,s.replaceAll("_"," ")]));
  options("language",opts.languages.map(c=>[c,langNames[c]]));coords();await history();
}catch(e){fail(e);}})();
