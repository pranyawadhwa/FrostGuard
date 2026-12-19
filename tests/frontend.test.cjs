const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

async function dashboard() {
  const elements = new Map(), calls = [];
  function element(id) {
    if (!elements.has(id)) elements.set(id, {
      value:'', textContent:'', children:[], hidden:false,
      replaceChildren(...children) { this.children=children; },
      append(...children) { this.children.push(...children); },
      pause() {}, removeAttribute() {}
    });
    return elements.get(id);
  }
  const document = {getElementById:element, createElement:tag=>element(Symbol(tag))};
  const context = vm.createContext({document, window:{}, fetch:async (url, opts={})=>{
    calls.push({url, body:opts.body && JSON.parse(opts.body)});
    const data = url==='/api/config' ? {villages:[{id:'035749',name:'Goniana Kalan'}],crops:['Wheat']}
      : url==='/api/options' ? {growth_stages:['vegetative'],languages:['en','hi','pa']}
      : url==='/api/voice' ? {status:'local_mode'}
      : url==='/api/assessments' ? context.sample : [];
    return {ok:true,json:async()=>data};
  }});
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../frontend/app.js'),'utf8'),context);
  await new Promise(setImmediate);
  element('language').value='en';
  const assessment = {id:'a',status:'ok',crop:'Wheat',growth_stage:'vegetative',risk_score:50,
    risk_category:'Moderate',data_type:'simulated',simulated:true,weather_source:'frostguard-demo',
    result:{village_risk:{score:50}},advisories:{en:'English text',hi:'Hindi text',pa:'Punjabi text'},
    weather:{village_name:'Goniana Kalan',data_type:'simulated',retrieved_at:'snapshot-time',hourly:[],daily:[]}};
  context.sample=assessment;
  vm.runInContext('showAssessment(sample)',context);
  return {element,calls,context};
}

test('assessment displays the returned weather snapshot', async()=>{
  const {element,calls}=await dashboard();
  assert.equal(element('weather').children[0].textContent,'SIMULATED WEATHER');
  assert.match(element('weather').children[1].textContent,/snapshot-time/);
  assert.equal(calls.filter(c=>c.url.startsWith('/api/weather')).length,0);
});

test('tabs and profile selector share language and refresh history', async()=>{
  const {element,calls}=await dashboard();
  element('tabs').children[2].onclick();
  assert.equal(element('language').value,'pa');
  assert.equal(element('message').textContent,'Punjabi text');
  assert.match(element('voiceStatus').textContent,/Punjabi Polly audio is unavailable/);
  element('language').value='hi'; element('language').onchange();
  assert.equal(element('message').textContent,'Hindi text');
  assert.equal(element('tabs').children[1].className,'secondary active');
  assert.ok(calls.filter(c=>c.url==='/api/alerts').length>=3);
});

test('voice requests use the selected advisory language', async()=>{
  const {element,calls}=await dashboard();
  element('tabs').children[1].onclick();
  element('voiceBtn').onclick({currentTarget:{}});
  await new Promise(setImmediate);
  assert.deepEqual(calls.find(c=>c.url==='/api/voice').body,{text:'Hindi text',language:'hi'});
});

test('subsequent assessments use the language chosen in the tabs', async()=>{
  const {element,calls,context}=await dashboard();
  element('village').value='035749'; element('crop').value='Wheat'; element('stage').value='vegetative';
  vm.runInContext("farmer={id:'f',village_id:'035749',crop:'Wheat'}",context);
  element('tabs').children[2].onclick();
  element('assessBtn').onclick({currentTarget:{}});
  await new Promise(setImmediate);
  assert.equal(calls.find(c=>c.url==='/api/assessments').body.language,'pa');
});
