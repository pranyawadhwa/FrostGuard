import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { Activity, AlertTriangle, Bell, Check, ChevronRight, Cloud, CloudSun, Droplets, Headphones, Home, Languages, Leaf, LoaderCircle, MapPin, Menu, MessageSquare, RefreshCw, Send, ShieldCheck, Sprout, Thermometer, Users, Wind, X } from 'lucide-react'
import { api } from './api'
import { translations } from './translations'

const villagesFallback = [
  { id: '035749', name: 'Goniana Kalan', latitude: 30.3419, longitude: 74.9487 },
  { id: '035740', name: 'Gill Patti', latitude: 30.27535, longitude: 74.94087 },
  { id: '035734', name: 'Bhucho Kalan', latitude: 30.2376, longitude: 75.0816 },
]
const crops = ['Wheat', 'Mustard', 'Potato']
const nav = [ ['Overview', Home], ['Village intelligence', MapPin], ['Register farmer', Users], ['Frost assessment', Activity], ['Voice advisory', Headphones], ['Alert history', Bell], ['Feedback', MessageSquare] ]
const navKey = { 'Overview':'Overview', 'Village intelligence':'Village', 'Register farmer':'Register', 'Frost assessment':'Assessment', 'Voice advisory':'Voice', 'Alert history':'Alerts', 'Feedback':'Feedback' }
const cropKey = { Wheat:'cropWheat', Mustard:'cropMustard', Potato:'cropPotato' }
const stageKeys = ['stageSowing','stageGermination','stageVegetative','stageFlowering','stageMaturity']
function scoreWeather(w) {
  const min = w?.daily?.map(x => x.temperature_2m_min).filter(Number.isFinite)
  const minTemp = min?.length ? Math.min(...min) : null
  const hours = w?.hourly || []
  const cold = hours.filter(h => Number.isFinite(h.temperature_2m) && h.temperature_2m <= 4)
  const humidity = cold.length ? avg(cold.map(h => h.relative_humidity_2m)) : avg(hours.map(h => h.relative_humidity_2m))
  let score = minTemp == null ? null : Math.max(0, Math.min(100, Math.round((8 - minTemp) * 9 + (humidity || 0) * .22)))
  const category = score == null ? 'Unavailable' : score >= 65 ? 'High' : score >= 35 ? 'Moderate' : 'Low'
  const coldHours = hours.filter(h => Number.isFinite(h.temperature_2m)).sort((a,b) => a.temperature_2m-b.temperature_2m)
  const peak = coldHours[0] || hours[0] || {}
  return { score, category, minTemp, humidity: peak.relative_humidity_2m ?? humidity, wind: peak.wind_speed_10m, cloud: peak.cloud_cover, dew: peak.dew_point_2m, peak }
}
function avg(values) { const v = values.filter(Number.isFinite); return v.length ? v.reduce((a,b)=>a+b,0)/v.length : null }
function fmt(value, unit = '') { return Number.isFinite(value) ? `${Math.round(value * 10) / 10}${unit}` : '—' }
function relativeTime(value, t) { if (!value) return t.unavailable; const n = Math.max(0, Math.floor((Date.now()-new Date(value).getTime())/60000)); return n < 1 ? t.justNow : n < 60 ? `${n} ${t.minAgo}` : `${Math.floor(n/60)} ${t.hrAgo}` }
function dateTime(value,language) { return new Date(value).toLocaleString(language==='hi'?'hi-IN':language==='pa'?'pa-IN':'en-IN') }

export default function App() {
  const [page, setPage] = useState('Overview')
  const [language, setLanguage] = useState('en')
  const [villages, setVillages] = useState(villagesFallback)
  const [weather, setWeather] = useState([])
  const [farmers, setFarmers] = useState([])
  const [alerts, setAlerts] = useState([])
  const [assessments, setAssessments] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [apiOnline, setApiOnline] = useState(false)
  const [activeVillage, setActiveVillage] = useState(villagesFallback[0].id)
  const [busy, setBusy] = useState(false)
  const [mobileNav, setMobileNav] = useState(false)
  const [selectedFarmer, setSelectedFarmer] = useState('')
  const [voiceResult, setVoiceResult] = useState(null)
  const t = translations[language]
  const languageRef = useRef(language)
  useEffect(() => { languageRef.current=language; document.documentElement.lang = language }, [language])

  const refresh = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [v, w, f, a] = await Promise.all([api.villages(), api.weather(), api.farmers(), api.alerts()])
      setVillages(v); setWeather(w.weather || []); setFarmers(f); setAlerts(a); setApiOnline(true)
      setActiveVillage(current => v.some(x=>x.id===current) ? current : v[0]?.id)
    } catch (e) { const currentT=translations[languageRef.current]; setApiOnline(false); setError(`${currentT.errorConnect} ${e.message}. ${currentT.startBackend}`) }
    finally { setLoading(false) }
  }, [])
  useEffect(() => { refresh() }, [refresh])
  useEffect(() => { if (notice) { const id = setTimeout(()=>setNotice(''), 5000); return ()=>clearTimeout(id) } }, [notice])

  const records = useMemo(() => villages.map(v => ({ village:v, weather:weather.find(w=>w.village_id===v.id), risk:scoreWeather(weather.find(w=>w.village_id===v.id)) })), [villages, weather])
  const selected = records.find(x=>x.village.id===activeVillage) || records[0]
  const dataTypes = [...new Set(weather.map(w=>w.data_type))]
  const isSimulated = weather.length > 0 && weather.every(w=>w.data_type==='simulated')
  const freshness = weather.length ? relativeTime(weather.reduce((latest,w)=>new Date(w.retrieved_at)>new Date(latest) ? w.retrieved_at : latest, weather[0].retrieved_at), t) : t.unavailable
  const go = p => { setPage(p); setMobileNav(false); setError('') }

  async function submitForm(event, fn, success) {
    event.preventDefault(); const form = event.currentTarget; setBusy(true); setError('')
    try { await fn(new FormData(form)); setNotice(success); form.reset(); await refresh() }
    catch(e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function register(data) {
    const farmer = await api.register({ name: String(data.get('name')).trim(), phone: String(data.get('phone')).trim() || null, village_id: data.get('village_id'), crop: data.get('crop'), language: data.get('language'), sms_consent: data.get('sms_consent') === 'on' })
    setSelectedFarmer(farmer.id)
  }
  async function assess(data) {
    const result = await api.assess({ village_id: data.get('village_id'), crop: data.get('crop') })
    setAssessments(current => [result, ...current]); setActiveVillage(result.village_id)
    setNotice(t.pendingNotice)
  }
  async function voice(data) {
    const result = await api.voice({ text: String(data.get('text')).trim(), language: data.get('language') })
    setVoiceResult(result); setNotice(t.advisoryReturned)
  }
  async function feedback(data) { await api.feedback({ farmer_id: data.get('farmer_id') || null, rating: Number(data.get('rating')), comment: String(data.get('comment')).trim() }) }

  return <div className="app-shell">
    <aside className={`sidebar ${mobileNav?'open':''}`}>
      <div className="brand"><div className="brand-mark"><Sprout size={22}/></div><div><strong>FrostGuard</strong><span>{t.farmerAdvisory}</span></div><button className="icon-btn close-nav" onClick={()=>setMobileNav(false)} aria-label={t.closeMenu}><X size={19}/></button></div>
      <div className="pilot-label"><span className="pulse-dot"/> {t.pilot}</div>
      <div className="nav-title">{t.workspace}</div>
      <nav aria-label="Main navigation">{nav.map(([label, Icon])=><button key={label} onClick={()=>go(label)} className={`nav-item ${page===label?'active':''}`}><Icon size={18}/><span>{t[`nav${navKey[label]}`]}</span>{label==='Alert history'&&alerts.length>0&&<em>{alerts.length}</em>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="help-card"><div className="help-icon"><ShieldCheck size={18}/></div><b>{t.localDesign}</b><p>{t.localDesc}</p></div><div className="profile"><div className="avatar">FG</div><div><b>{t.pilotName}</b><span>{t.location}</span></div><span className="online-dot" title={apiOnline?t.connected:t.offline}/></div></div>
    </aside>
    {mobileNav&&<button className="scrim" onClick={()=>setMobileNav(false)} aria-label={t.closeMenu}/>}
    <main className="main-area">
      <header className="topbar"><button className="icon-btn menu-btn" onClick={()=>setMobileNav(true)} aria-label={t.openMenu}><Menu size={21}/></button><div className="crumb">FrostGuard <ChevronRight size={14}/> <b>{t[`nav${navKey[page]}`]}</b></div><div className="top-actions"><span className={`connection ${apiOnline?'connected':''}`}><i/>{apiOnline?t.connected:t.offline}</span><label className="lang-select"><Languages size={16}/><select aria-label={t.preferredLanguage} value={language} onChange={e=>setLanguage(e.target.value)}><option value="en">{t.english}</option><option value="hi">{t.hindi}</option><option value="pa">{t.punjabi}</option></select></label><button className="icon-btn refresh-btn" onClick={refresh} aria-label={t.refresh} disabled={loading}><RefreshCw size={17} className={loading?'spin':''}/></button></div></header>
      <div className="content">
        {error&&<div className="alert-banner error-banner" role="alert"><AlertTriangle size={18}/><span>{error}</span><button onClick={()=>setError('')} aria-label={t.dismiss}><X size={16}/></button></div>}
        {notice&&<div className="alert-banner success-banner" role="status"><Check size={18}/><span>{notice}</span><button onClick={()=>setNotice('')} aria-label={t.dismiss}><X size={16}/></button></div>}
        {page==='Overview'&&<><div className="page-heading"><div><div className="eyebrow">{t.homeEyebrow}</div><h1>{t.greeting}{language==='en'?', farmer':''} <span className="wave">☀️</span></h1><p>{t.homeSubtitle}</p></div><button className="button primary" onClick={()=>go('Frost assessment')}><Activity size={17}/>{t.assessmentAction}<ChevronRight size={17}/></button></div>
          <div className="overview-workspace"><section className="field-feature"><div className="field-photo"><img src="https://images.unsplash.com/photo-1755689798921-f704a8a670bd?auto=format&fit=crop&w=1400&q=85" alt={t.aerialPhotoAlt}/><div className="field-photo-shade"/><div className="field-photo-top"><span><MapPin size={14}/> {t.pilot}</span><span>{t.imageIllustrative}</span></div><div className="field-photo-bottom"><span className="field-kicker">{t.fieldWatch}</span><h2>{t.location}</h2><p>{t.snapshotNote}</p></div><div className="field-photo-corner"><Sprout size={18}/></div></div><div className="field-village-list">{records.map(({village,risk,weather:w})=><button key={village.id} onClick={()=>setActiveVillage(village.id)} className={activeVillage===village.id?'selected':''}><span className="field-village-pin"><MapPin size={14}/></span><span className="field-village-name"><b>{village.name}</b><small>{w?relativeTime(w.retrieved_at,t):t.unavailable}</small></span><RiskPill category={risk.category} t={t}/></button>)}</div></section><WeatherSnapshot selected={selected} alerts={alerts} go={go} t={t} language={language}/></div>
          <div className="stats-grid"><Stat icon={Users} label={t.farmers} value={loading?'?':farmers.length} note={t.fromRegistry}/><Stat icon={MapPin} label={t.villages} value="03" note={t.pilotLocations}/><Stat icon={Activity} label={t.risk} value={`${records.filter(x=>x.risk.category==='High').length} ${t.high}`} note={t.indicativeEstimate} tone="risk-stat"/><Stat icon={Cloud} label={t.weatherFreshness} value={freshness} note={dataTypes.length?dataTypes.map(x=>x==='forecast'?t.forecast.toUpperCase():x=== 'simulated'?t.simulated.toUpperCase():x.toUpperCase()).join(' + '):t.waitingWeather} small/></div>
          <div className="section-row"><div><h2>{t.snapshot}</h2><p>{t.snapshotNote}</p></div><button className="text-button" onClick={()=>go('Village intelligence')}>{t.explore} <ChevronRight size={16}/></button></div>
          <div className="village-cards">{records.map(({village,risk,weather:w})=><VillageCard key={village.id} village={village} risk={risk} weather={w} t={t} language={language} onClick={()=>{setActiveVillage(village.id);go('Village intelligence')}}/>)}</div>
          <div className="bottom-grid"><section className="panel"><div className="panel-heading"><div><h3>{t.recentAssessments}</h3><p>{t.sessionRequests}</p></div><Activity size={19}/></div>{assessments.length===0?<div className="empty-small"><div className="empty-icon"><Activity size={18}/></div><div><b>{t.noRecentAssessments}</b><p>{t.runAssessment}</p></div></div>:<div className="recent-list">{assessments.slice(0,4).map(a=><div className="recent-row" key={a.id}><div className="recent-symbol"><Leaf size={16}/></div><div><b>{villages.find(v=>v.id===a.village_id)?.name} · {t[cropKey[a.crop]]||a.crop}</b><small>{dateTime(a.created_at,language)} · {t.queued}</small></div><span className="status-pending">{t.queued}</span></div>)}</div>}</section><section className="panel weather-panel"><div className="panel-heading"><div><h3>{t.weatherStatus}</h3><p>{t.weatherStatusNote}</p></div><CloudSun size={20}/></div>{records.map(({village,weather:w})=><div className="weather-row" key={village.id}><span className="mini-location"><MapPin size={14}/></span><b>{village.name}</b><DataBadge type={w?.data_type} t={t}/><span>{w?relativeTime(w.retrieved_at,t):t.unavailable}</span></div>)}</section></div>
        </>}
        {page==='Village intelligence'&&<VillagePage records={records} active={activeVillage} setActive={setActiveVillage} loading={loading} t={t} language={language}/>} 
        {page==='Register farmer'&&<RegisterPage villages={villages} language={language} t={t} onSubmit={e=>submitForm(e,register,t.farmerSaved)} busy={busy} selectedFarmer={selectedFarmer}/>}
        {page==='Frost assessment'&&<AssessmentPage records={records} villages={villages} active={activeVillage} setActive={setActiveVillage} loading={loading} assessments={assessments} onSubmit={e=>submitForm(e,assess,t.assessmentQueued)} busy={busy} language={language} t={t}/>}
        {page==='Voice advisory'&&<VoicePage language={language} t={t} onSubmit={e=>submitForm(e,voice,t.advisoryReturned)} busy={busy} result={voiceResult}/>}
        {page==='Alert history'&&<AlertsPage alerts={alerts} villages={villages} loading={loading} t={t} language={language}/>}
        {page==='Feedback'&&<FeedbackPage farmers={farmers} t={t} onSubmit={e=>submitForm(e,feedback,t.thanksFeedback)} busy={busy}/>}
        <footer className="footer"><span>{t.footer}</span><span>{t.footerNote}</span></footer>
      </div>
    </main>
  </div>
}

function Stat({icon:Icon,label,value,note,tone='',small=false}) { return <div className={`stat-card ${tone}`}><div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon size={17}/></span></div><div className={`stat-value ${small?'small-value':''}`}>{value}</div><div className="stat-note">{note}</div></div> }
function WeatherSnapshot({selected,alerts,go,t,language}) {
  const days=selected?.weather?.daily?.slice(0,3)||[]
  const locale=language==='hi'?'hi-IN':language==='pa'?'pa-IN':'en-IN'
  return <aside className="weather-stack"><section className="weather-feature"><div className="weather-feature-top"><span><CloudSun size={15}/>{t.selectedWeather}</span><DataBadge type={selected?.weather?.data_type} t={t}/></div><div className="weather-main-reading"><div><span>{t.threeDayMin}</span><strong>{fmt(selected?.risk.minTemp,'°')}</strong><small>{t.minTemp}</small></div><div className="weather-sun"><CloudSun size={41}/><i/></div></div><div className="weather-village-name"><MapPin size={13}/>{selected?.village.name||t.unavailable}<span><RiskPill category={selected?.risk.category||'Unavailable'} t={t}/></span></div><div className="weather-metric-row"><div><Droplets size={15}/><small>{t.humidity}</small><b>{fmt(selected?.risk.humidity,'%')}</b></div><div><Wind size={15}/><small>{t.wind}</small><b>{fmt(selected?.risk.wind,' km/h')}</b></div><div><Cloud size={15}/><small>{t.cloud}</small><b>{fmt(selected?.risk.cloud,'%')}</b></div></div><div className="weather-forecast-title">{t.forecastDays}<span>{selected?.weather?relativeTime(selected.weather.retrieved_at,t):t.unavailable}</span></div><div className="weather-days">{days.map((day,index)=><div key={day.date} className="weather-day"><span>{new Date(`${day.date}T12:00:00`).toLocaleDateString(locale,{weekday:'short'})}</span><div className="day-bar"><i style={{width:`${Math.max(14,Math.min(100,(day.temperature_2m_min+5)*4))}%`}}/></div><b>{fmt(day.temperature_2m_min,'°')}</b></div>)}</div></section><button className="alerts-mini" onClick={()=>go('Alert history')}><span className="alerts-mini-icon"><Bell size={16}/></span><span><b>{alerts.length?`${alerts.length} ${t.alert}${alerts.length===1?'':t.alertSuffix}`:t.noSavedAlerts}</b><small>{t.alertsAction}</small></span><ChevronRight size={17}/></button></aside>
}
function RiskPill({category,t}) { const cls=category==='High'?'high':category==='Moderate'?'moderate':category==='Low'?'low':'neutral';const label=t[category.toLowerCase()]||category;return <span className={`risk-pill ${cls}`}><i/>{label} {t.riskWord}</span> }
function DataBadge({type,t}) { return <span className={`data-chip ${type==='simulated'?'sim':''}`}>{type==='forecast'?t.forecast.toUpperCase():type==='simulated'?t.simulated.toUpperCase():t.noData.toUpperCase()}</span> }
function VillageCard({village,risk,weather,onClick,t}) { return <button className={`village-card card-${risk.category.toLowerCase()}`} onClick={onClick}><div className="village-card-head"><div className="pin-box"><MapPin size={17}/></div><ChevronRight size={17}/></div><b>{village.name}</b><span className="village-coord">{village.latitude.toFixed(4)}° N · {village.longitude.toFixed(4)}° E</span><div className="village-card-bottom"><RiskPill category={risk.category} t={t}/><span className="score-mini">{risk.score==null?'—':`${risk.score}/100`}</span></div><div className="risk-track" aria-label={`${risk.score ?? 0} out of 100 indicative risk`}><span style={{width:`${risk.score ?? 0}%`}}/></div><div className="data-foot"><DataBadge type={weather?.data_type} t={t}/><span>{weather?relativeTime(weather.retrieved_at,t):t.unavailable}</span></div></button> }


function VillagePage({records,active,setActive,loading,t}) { const selected=records.find(x=>x.village.id===active)||records[0]; return <><PageTitle eyebrow={t.pageVillageTitle.toUpperCase()} title={t.pageVillageTitle} text={t.pageVillageDesc} t={t}/><div className="notice info-notice"><CloudSun size={18}/><span>{t.dataCaution}</span></div><div className="intel-layout"><section className="panel map-panel"><div className="map-top"><div><h3>{t.pilotMap}</h3><p>{t.representativePoints}</p></div><span className="map-tag"><MapPin size={14}/> 3 {t.villages.toLowerCase()}</span></div><VillageMap records={records} active={active} setActive={setActive} label={t.mapLabel}/><div className="map-legend"><span><i className="legend-pin"/>{t.configuredVillage}</span><span><i className="legend-outline"/>{t.districtIllustrative}</span></div><div className="map-credit">{t.mapCredit}</div></section><section className="panel detail-panel"><div className="detail-kicker">{t.selectedVillage}</div>{selected&&<><div className="detail-title"><h2>{selected.village.name}</h2><RiskPill category={selected.risk.category} t={t}/></div><div className="detail-coord">{selected.village.latitude}° N, {selected.village.longitude}° E</div><div className="score-display"><div className="score-num">{selected.risk.score??'—'}<small>/100</small></div><div><b>{t.indicativeScore}</b><span>{t.weatherEstimate}</span></div></div><div className="detail-metrics"><Metric icon={Thermometer} label={t.minTemp} value={fmt(selected.risk.minTemp,' °C',t)}/><Metric icon={Droplets} label={t.humidity} value={fmt(selected.risk.humidity,'%')}/><Metric icon={Wind} label={t.wind} value={fmt(selected.risk.wind,' km/h')}/><Metric icon={Cloud} label={t.cloud} value={fmt(selected.risk.cloud,'%')}/></div><div className="source-box"><DataBadge type={selected.weather?.data_type} t={t}/><span>{selected.weather?.provider||t.unavailable}</span></div><div className="updated-line">{t.lastRetrieved}: {relativeTime(selected.weather?.retrieved_at,t)}</div></>}</section></div><div className="section-row page-section-row"><div><h2>{t.villageCompare}</h2><p>{t.villageCompareDesc}</p></div></div><div className="village-cards">{records.map(r=><VillageCard key={r.village.id} {...r} t={t} onClick={()=>setActive(r.village.id)}/>)}</div>{loading&&<LoadingLine t={t}/>}</> }

function VillageMap({records,active,setActive,label}) {
  const target=useRef(null); const mapRef=useRef(null); const markersRef=useRef(new globalThis.Map())
  useEffect(()=>{
    if(!target.current||mapRef.current)return
    const map=L.map(target.current,{scrollWheelZoom:false}).setView([30.291,74.997],11)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:18,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}).addTo(map)
    mapRef.current=map
    return ()=>{map.remove();mapRef.current=null}
  },[])
  useEffect(()=>{
    const map=mapRef.current;if(!map)return
    const present=new Set(records.map(r=>r.village.id))
    for(const [id,marker] of markersRef.current){if(!present.has(id)){marker.remove();markersRef.current.delete(id)}}
    for(const item of records){
      const {village,risk}=item;const color=risk.category==='High'?'#bd6256':risk.category==='Moderate'?'#b58a38':'#3c8a55'
      let marker=markersRef.current.get(village.id)
      if(!marker){marker=L.circleMarker([village.latitude,village.longitude],{radius:9,weight:3,color:'#fff',fillColor:color,fillOpacity:1}).addTo(map);marker.bindTooltip(village.name,{permanent:true,direction:'top',offset:[0,-7],className:'village-tooltip'});marker.on('click',()=>setActive(village.id));markersRef.current.set(village.id,marker)}
      marker.setStyle({fillColor:color,radius:active===village.id?11:9,weight:active===village.id?4:3})
    }
  },[records,active,setActive])
  return <div ref={target} className="map-canvas" role="application" aria-label={label}/>
}
function Metric({icon:Icon,label,value}) {return <div className="metric"><span className="metric-icon"><Icon size={16}/></span><span><small>{label}</small><b>{value}</b></span></div>}
function RegisterPage({villages,language,t,onSubmit,busy,selectedFarmer}) {
  const stages = ['Sowing','Germination','Vegetative growth','Flowering','Maturity']
  return <><PageTitle eyebrow={t.navRegister.toUpperCase()} title={t.pageRegisterTitle} text={t.pageRegisterDesc} t={t}/><div className="form-layout"><section className="panel form-panel"><form onSubmit={onSubmit}><div className="form-grid"><Field label={t.farmerName} required><input name="name" required maxLength="100" placeholder={language==='en'?'e.g. Gurpreet Singh':t.farmerName} autoComplete="name"/></Field><Field label={t.mobile} hint={t.mobileHint}><input name="phone" type="tel" maxLength="20" placeholder="+91 98765 43210" autoComplete="tel"/></Field><Field label={t.village} required><select name="village_id" required defaultValue=""><option value="" disabled>{t.selectVillage}</option>{villages.map(v=><option value={v.id} key={v.id}>{v.name}</option>)}</select></Field><Field label={t.mainCrop} required><select name="crop" defaultValue="Wheat">{crops.map(c=><option key={c} value={c}>{t[cropKey[c]]}</option>)}</select></Field><Field label={t.growthStage} hint={t.growthHint}><select name="growth_stage" defaultValue=""><option value="">{t.selectStage}</option>{stages.map((x,i)=><option key={x}>{t[stageKeys[i]]}</option>)}</select></Field><Field label={t.preferredLanguage} required><select name="language" defaultValue={language}><option value="en">{t.english}</option><option value="hi">{t.hindi}</option><option value="pa">{t.punjabi}</option></select></Field></div><label className="checkbox-row"><input type="checkbox" name="sms_consent"/><span>{t.smsConsent}</span></label><div className="form-actions"><button className="button primary" type="submit" disabled={busy}>{busy?<LoaderCircle className="spin" size={17}/>:<Users size={17}/>} {busy?t.saving:t.registerButton}</button><span>{t.saveBackend}</span></div></form>{selectedFarmer&&<div className="created-note"><Check size={17}/>{t.createdFarmer}</div>}</section><section className="side-explainer"><div className="illustration-card"><img className="illustration-image" src="https://images.unsplash.com/photo-1755689798921-f704a8a670bd?auto=format&fit=crop&w=900&q=80" alt={t.aerialPhotoAlt}/><div className="photo-caption">{t.aerialPhotoCaption}</div><div className="illustration-icon"><Sprout size={32}/></div><h3>{t.localGuidance}</h3><p>{t.localGuidanceDesc}</p><div className="explainer-rule"/><div className="explainer-row"><MapPin size={16}/><span>{t.limitedVillages}</span></div><div className="explainer-row"><Leaf size={16}/><span>{t.supportedCrops}</span></div><div className="explainer-row"><Languages size={16}/><span>{t.supportedLanguages}</span></div></div><div className="notice compact-notice"><ShieldCheck size={17}/><span>{t.demoDetails}</span></div></section></div></>
}


function AssessmentPage({records,villages,active,setActive,loading,assessments,onSubmit,busy,language,t}) {
 const selected=records.find(x=>x.village.id===active)||records[0]
 return <><PageTitle eyebrow={t.navAssessment.toUpperCase()} title={t.pageAssessmentTitle} text={t.pageAssessmentDesc} t={t}/><div className="notice info-notice"><Activity size={18}/><span>{t.queuedOnly}</span></div><div className="assessment-layout"><section className="panel assessment-main"><div className="assessment-select"><Field label={t.village}><select value={active||''} onChange={e=>setActive(e.target.value)}>{villages.map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></Field><Field label={t.selectCrop}><select id="assessment-crop" defaultValue="Wheat" onChange={e=>{const hidden=document.getElementById('assessment-crop-hidden');if(hidden)hidden.value=e.target.value}}>{crops.map(c=><option key={c} value={c}>{t[cropKey[c]]}</option>)}</select></Field></div>{selected&&<><div className="assessment-score"><div className={`big-score ${selected.risk.category.toLowerCase()}`}>{selected.risk.score??'?'}<small>/100</small></div><div><RiskPill category={selected.risk.category} t={t}/><h3>{t.villageIndicator}</h3><p>{t.personalizedUnavailable}</p></div><DataBadge type={selected.weather?.data_type} t={t}/></div><div className="metric-grid"><Metric icon={Thermometer} label={t.minimumTemperature} value={fmt(selected.risk.minTemp,' \u00b0C')}/><Metric icon={Droplets} label={t.relativeHumidity} value={fmt(selected.risk.humidity,'%')}/><Metric icon={Wind} label={t.wind} value={fmt(selected.risk.wind,' km/h')}/><Metric icon={Cloud} label={t.cloud} value={fmt(selected.risk.cloud,'%')}/></div><div className="factor-area"><h3>{t.weatherFactors}</h3><div className="factor-list"><Factor text={t.minimumForecastFactor} value={fmt(selected.risk.minTemp,' \u00b0C')}/><Factor text={t.humidityFactor} value={fmt(selected.risk.humidity,'%')}/><Factor text={t.dewFactor} value={fmt(selected.risk.dew,' \u00b0C')}/></div></div><div className="advisory-box"><div className="advisory-icon"><ShieldCheck size={20}/></div><div><b>{t.cropAdvisory}</b><p>{t.engineMissing}</p></div></div><form onSubmit={onSubmit}><input type="hidden" name="village_id" value={active}/><input type="hidden" name="crop" id="assessment-crop-hidden" value="Wheat"/><button className="button primary full-button" type="submit" disabled={busy||loading}>{busy?<LoaderCircle className="spin" size={17}/>:<Activity size={17}/>} {t.requestAssessment}</button></form></>}</section><aside className="panel recent-assessment"><div className="panel-heading"><div><h3>{t.recentRequests}</h3><p>{t.assessmentQueue}</p></div><Activity size={18}/></div>{assessments.length?<div className="recent-list">{assessments.map(a=><div className="recent-row" key={a.id}><div className="recent-symbol"><Leaf size={16}/></div><div><b>{villages.find(v=>v.id===a.village_id)?.name}</b><small>{t[cropKey[a.crop]]||a.crop} ? {dateTime(a.created_at,language)}</small></div><span className="status-pending">{t.queued}</span></div>)}</div>:<div className="empty-state"><div className="empty-icon"><Activity size={20}/></div><b>{t.noAssessmentRequests}</b><p>{t.requestsShowHere}</p></div>}</aside></div></>
}

function Factor({text,value}) {return <div className="factor-row"><span className="factor-check"><Check size={13}/></span><span>{text}</span><b>{value}</b></div>}

function VoicePage({language,t,onSubmit,busy,result}) {
 const [choice,setChoice]=useState(language)
 return <><PageTitle eyebrow={t.navVoice.toUpperCase()} title={t.pageVoiceTitle} text={t.pageVoiceDesc} t={t}/><div className="voice-layout"><section className="panel voice-panel"><div className="voice-art"><div><Headphones size={30}/></div><span className="sound-wave"><i/><i/><i/><i/><i/></span></div><h2>{t.getAdvisory}</h2><p className="voice-subtitle">{t.voiceLimit}</p><form onSubmit={onSubmit}><Field label={t.advisoryLanguage}><div className="language-cards">{[['en',t.english],['hi',t.hindi],['pa',t.punjabi]].map(([id,label])=><label className={`language-card ${choice===id?'selected':''}`} key={id}><input type="radio" name="language" value={id} checked={choice===id} onChange={()=>setChoice(id)}/><span>{label}</span>{choice===id&&<Check size={15}/>}</label>)}</div></Field><Field label={t.advisoryText} hint={t.textLimit}><textarea name="text" required maxLength="1500" rows="5" placeholder={t.advisoryPlaceholder} defaultValue={t.advisorySample}/></Field><button className="button primary" type="submit" disabled={busy}>{busy?<LoaderCircle className="spin" size={17}/>:<Send size={16}/>} {t.sendVoice}</button></form>{result&&<div className="voice-result"><div className="result-heading"><Check size={16}/><b>{t.returnedText}</b><span className="data-chip sim">{t.textOnly}</span></div><p>{result.text}</p><small>{t.languageStatus}: {result.language==='hi'?t.hindi:result.language==='pa'?t.punjabi:t.english} / {t.status}: {result.status}</small><div className="audio-unavailable"><Headphones size={16}/>{t.noAudio}</div></div>}</section><aside className="voice-side"><div className="voice-side-icon"><Languages size={21}/></div><h3>{t.localLanguages}</h3><p>{t.voiceDescription}</p><div className="voice-language-list">{[['en',t.english],['hi',t.hindi],['pa',t.punjabi]].map(([id,label])=><div key={id}><span>{label}</span><code>{id}</code></div>)}</div><div className="notice compact-notice"><AlertTriangle size={17}/><span>{t.noSpeech}</span></div></aside></div></>
}


function AlertsPage({alerts,villages,loading,t,language}) {
 return <><PageTitle eyebrow={t.navAlerts.toUpperCase()} title={t.pageAlertsTitle} text={t.pageAlertsDesc} t={t}/><div className="notice info-notice"><Bell size={18}/><span>{t.alertsExplain}</span></div><section className="panel alerts-panel"><div className="panel-heading"><div><h3>{t.savedAlerts}</h3><p>{alerts.length} {t.alert}{t.alertSuffix} {t.alertsFromBackend}</p></div><Bell size={19}/></div>{loading?<LoadingLine t={t}/>:alerts.length===0?<div className="empty-state"><div className="empty-icon"><Bell size={21}/></div><b>{t.noSavedAlerts}</b><p>{t.alertsAppear}</p></div>:<div className="alert-list">{alerts.map(a=><article className="alert-item" key={a.id}><div className="alert-symbol"><AlertTriangle size={19}/></div><div className="alert-body"><div className="alert-top"><b>{villages.find(v=>v.id===a.village_id)?.name||t.pilotName}</b><time>{dateTime(a.created_at,language)}</time></div><p>{a.message}</p><div className="alert-tags"><span><Leaf size={13}/>{t[cropKey[a.crop]]||a.crop}</span><span><Languages size={13}/>{a.language==='hi'?t.hindi:a.language==='pa'?t.punjabi:t.english}</span></div></div></article>)}</div>}</section></>
}


function FeedbackPage({farmers,onSubmit,busy,t}) {
 return <><PageTitle eyebrow={t.navFeedback.toUpperCase()} title={t.pageFeedbackTitle} text={t.pageFeedbackDesc} t={t}/><div className="feedback-layout"><section className="panel form-panel"><form onSubmit={onSubmit}><Field label={t.rating} required><div className="rating-options">{[1,2,3,4,5].map(n=><label key={n}><input type="radio" name="rating" value={n} required/><span>{n}</span></label>)}</div><div className="rating-ends"><span>{t.needsWork}</span><span>{t.veryHelpful}</span></div></Field><Field label={t.comment} hint={t.optional1000}><textarea name="comment" maxLength="1000" rows="5" placeholder={t.commentPlaceholder}/></Field><Field label={t.farmerProfile} hint={t.optional}><select name="farmer_id" defaultValue=""><option value="">{t.noFarmerLink}</option>{farmers.map(f=><option value={f.id} key={f.id}>{f.name} / {f.village_id}</option>)}</select></Field><button className="button primary" disabled={busy}>{busy?<LoaderCircle className="spin" size={17}/>:<Send size={16}/>} {t.submitFeedback}</button></form></section><aside className="feedback-aside"><div className="feedback-art"><MessageSquare size={31}/></div><h3>{t.experienceMatters}</h3><p>{t.feedbackDescription}</p><div className="privacy-line"><ShieldCheck size={16}/>{t.noProfileNeeded}</div></aside></div></>
}


function Field({label,required,hint,children}) {return <label className="field"><span className="field-label">{label}{required&&<i> *</i>}</span>{children}{hint&&<small>{hint}</small>}</label>}
function PageTitle({eyebrow,title,text,t}) {return <div className="page-heading subpage-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{text}</p></div></div>}
function LoadingLine({t}) {return <div className="loading-line"><LoaderCircle className="spin" size={17}/> {t.checking}</div>}
