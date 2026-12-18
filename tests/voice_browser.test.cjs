// Run with node --test tests/voice_browser.test.cjs. No microphone or network required.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const script = fs.readFileSync('app/voice.html','utf8').split('<script>')[1].split('</script>')[0];

function browser() {
  const elements = {}, calls = [], timers = new Map();
  const element = () => ({append(){}, replaceChildren(){}, focus(){}, value:''});
  const context = {
    document: {createElement:element, createTextNode:x=>x,
      getElementById:id=>elements[id] ||= element()},
    setTimeout(fn,ms){ timers.set(ms,fn); return ms; },
    clearTimeout(ms){ timers.delete(ms); },
    crypto:require('node:crypto'), AbortSignal,
    fetch:async (url,options)=>{
      calls.push([url, JSON.parse(options.body)]);
      return {ok:true, json:async()=>({reply:'Hello'})};
    },
    SpeechRecognition:class {
      start(){ context.mic=this; }
      abort(){ this.aborted=true; }
    },
    SpeechSynthesisUtterance:class {},
    speechSynthesis:{speak(u){context.speech=u;},cancel(){}}
  };
  context.window=context;
  vm.runInNewContext(script,context);
  context.document.getElementById('text');
  context.document.getElementById('phone').value='00000 00051';
  elements.start.onclick();
  return {context,elements,calls,timers};
}

test('one final transcript per turn, no listening during playback, distinct IDs',async()=>{
  const {context:c,elements:e,calls,timers}=browser();
  const mic=c.mic;
  mic.onstart();
  assert.equal(e.state.textContent,'Listening');
  const result=Object.assign([{transcript:'Book S one'}],{isFinal:true});
  const event={results:[result],resultIndex:0};
  mic.onresult(event);
  mic.onresult(event);
  await new Promise(setImmediate);
  assert.equal(mic.aborted,true);
  assert.equal(calls.length,1);
  assert.equal(calls[0][0],'/webhook/message');
  assert.equal(calls[0][1].text,'S1');
  assert.equal(calls[0][1].from,'+910000000051');
  assert.equal(e.state.textContent,'Speaking');
  assert.equal(timers.has(450),false);
  c.speech.onend();
  timers.get(450)();
  assert.notEqual(c.mic,mic);
  c.mic.onresult(event);
  await new Promise(setImmediate);
  assert.notEqual(calls[0][1].message_id,calls[1][1].message_id);
  e.end.onclick();
  c.speech.onend();
  assert.equal(e.state.textContent,'Disconnected');
});

test('denied recognition permits typed messages',async()=>{
  const {context:c,elements:e,calls}=browser();
  c.mic.onerror({error:'not-allowed'});
  assert.equal(e.state.textContent,'Text mode');
  e.text.value='What is the warranty?';
  e.form.onsubmit({preventDefault(){}});
  await new Promise(setImmediate);
  assert.equal(calls[0][1].text,'What is the warranty?');
});

test('stalled microphone falls back and mute resumes safely',()=>{
  const {context:c,elements:e,timers}=browser();
  timers.get(15000)();
  assert.equal(e.state.textContent,'Text mode');
  e.mute.onclick();
  c.mic.onstart();
  e.mute.onclick();
  assert.equal(c.mic.aborted,true);
  assert.equal(e.state.textContent,'Muted');
});
