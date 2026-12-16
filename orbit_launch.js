// Original eight-bar space theme. Schedule short phrases on the audio
// clock, independently of the rendering loop and the physics time step.
let musicOn=true,winVoice=true,volume=30,mix,clockTimer,nextNote=0,beat=0,gameSkyReady=false;
try{
  const prefs=JSON.parse(localStorage.getItem("orbit-audio-v1"));
  if(prefs && Number.isFinite(prefs.volume)){
    musicOn=!!prefs.musicOn;volume=clamp(prefs.volume,0,100);sound=!!prefs.sound;
    winVoice=prefs.winVoice!==false;
  }
}catch{}
const harmony=[[38,50,57,64],[34,50,53,60],[41,48,57,65],[36,48,55,62],
               [38,50,57,65],[43,50,58,62],[34,48,53,62],[36,48,55,64]];
const tune=[[69,76,77,72],[74,69,65,69],[72,76,81,79],[76,72,67,64],
            [65,69,72,77],[74,70,69,65],[69,72,77,81],[79,76,72,67]];
function tone(key,t,duration,level,attack){
  const osc=audio.createOscillator(), envelope=audio.createGain();
  osc.frequency.value=440*2**((key-69)/12);
  osc.type="sine";
  envelope.gain.setValueAtTime(0,t);
  envelope.gain.linearRampToValueAtTime(level,t+attack);
  envelope.gain.exponentialRampToValueAtTime(.0001,t+duration);
  osc.connect(envelope).connect(mix);
  osc.start(t);osc.stop(t+duration+.03);
}
function schedule(){
  const unit=60/76/2;
  nextNote=Math.max(nextNote,audio.currentTime+.015);
  while(nextNote<audio.currentTime+.45){
    const bar=Math.floor(beat/8), eighth=beat%8;
    if(!eighth)harmony[bar].forEach((pitch,i)=>tone(pitch,nextNote,5.2,i===0?.23:.13,.72));
    const pos=[0,3,4,6].indexOf(eighth);
    if(pos>=0){
      const pitch=tune[bar][pos];
      tone(pitch,nextNote,2.5,.085,.06);
      tone(pitch+12,nextNote+.04,1.2,.018,.035);
      tone(pitch,nextNote+.52,1.8,.019,.09);
    }
    beat=(beat+1)%64;nextNote+=unit;
  }
}
function updateSound(){
  const active=musicOn && volume>0;
  $("waves").setAttribute("d",active||sound?"M16 8q4 4 0 8M19 4q8 8 0 16":"M16 9L22 15M22 9l-6 6");
  try{localStorage.setItem("orbit-audio-v1",JSON.stringify({musicOn,sound,volume,winVoice}))}catch{}
  if(!window.AudioContext)return;
  if(!audio && !active)return;
  if(!audio)audio=new AudioContext();
  if(!mix){mix=audio.createGain();mix.gain.value=0;mix.connect(audio.destination)}
  mix.gain.setTargetAtTime(active?volume/100:0,audio.currentTime,.055);
  if(active && !document.hidden){
    audio.resume().catch(()=>{});
    if(!clockTimer){schedule();clockTimer=setInterval(schedule,180)}
  }else{
    clearInterval(clockTimer);clockTimer=0;
  }
}
document.addEventListener("visibilitychange",()=>{
  if(!audio)return;
  if(document.hidden){clearInterval(clockTimer);clockTimer=0;audio.suspend()}
  else updateSound();
});
function audioPanel(){
  const resume=phase==="live";
  showDialog("sound",heading("Sound settings")+
   '<div id="audioOptions"><button id="song"></button><div><label for="volume">Music volume <output id="volumeLabel" for="volume"></output></label>'+
   '<input type="range" id="volume" min="0" max="100" step="5"></div><button id="fx"></button>'+
   '<button id="winVoice"></button></div>'+
   '<div class="actions"><button class="primary" id="audioDone">'+(resume?"Resume":"Done")+'</button></div>');
  const slider=$("volume");
  function display(){
    slider.value=volume;
    slider.style.setProperty("--pct",volume+"%");
    $("volumeLabel").textContent=volume+"%";
    $("song").textContent="Space music "+(musicOn?"on":"off");
    $("song").setAttribute("aria-pressed",musicOn);
    $("fx").textContent="Mission sounds "+(sound?"on":"off");
    $("fx").setAttribute("aria-pressed",sound);
    $("winVoice").disabled=!sound;
    $("winVoice").textContent="Win voice "+(sound && winVoice?"on":"off");
    $("winVoice").setAttribute("aria-pressed",sound && winVoice);
    updateSound();
  }
  $("song").onclick=()=>{musicOn=!musicOn;if(!volume&&musicOn)volume=30;display()};
  $("fx").onclick=()=>{sound=!sound;display();beep([523,784])};
  $("winVoice").onclick=()=>{winVoice=!winVoice;display()};
  slider.oninput=()=>{volume=+slider.value;musicOn=volume>0;display()};
  $("close").onclick=$("audioDone").onclick=()=>{closeDialog();if(resume)setPhase("live")};
  display();
}
$("titleAudio").onclick=$("mute").onclick=audioPanel;

// A pre-rendered Bulgarian TTS clip plays just after the chime.
// The speech bubble stays visible even if the device has no audio output.
let praiseBuffer;
async function speakPraise(){
  if(!sound || !winVoice || !audio || document.hidden)return;
  const result=$("result"), start=audio.currentTime+.50;
  try {
    if(!praiseBuffer){
      const bytes=Uint8Array.from(atob("__PRAISE_WAV__"), c=>c.charCodeAt(0));
      praiseBuffer=await audio.decodeAudioData(bytes.buffer);
    }
    if(!sound || !winVoice || modal!=="result" || !result.isConnected || document.hidden)return;
    const voice=audio.createBufferSource(), volume=audio.createGain();
    voice.buffer=praiseBuffer;
    volume.gain.value=.48;
    voice.connect(volume).connect(audio.destination);
    voice.start(start);
  } catch {
    // The animation still works in browsers without WAV support.
  }
}

function updateLesson(f,state){
  const delta=f.incoming-f.out-f.lost;
  let idea;
  if(f.leak)idea=["Where did the air go?","The leak is a second way out. To keep the same amount of air in the tank, the inlet must replace both the crew’s air and the leak."];
  else if(s.index===1)idea=["Two valves, two jobs","The blue inlet adds air to the tank. The green outlet sets how much the crew can draw. Opening it wider than needed leaves extra capacity."];
  else if(f.power)idea=["Stored air buys time","Without the pump, air keeps leaving. A larger tank stores more air at the same pressure and temperature."];
  else if(f.solar || s.thermal || state==="hot" || state==="cold")
    idea=["Heat changes pressure","Heating makes the air molecules move faster. With the same amount of air in this tank, cooling lowers the pressure."];
  else if(!s.inlet || !s.outlet || state==="starved")
    idea=["The valve controls the gap","A smaller opening restricts flow. Air only moves through an open valve when the pressure is higher on the inlet side."];
  else if(Math.abs(delta)<.00025)
    idea=["The flows are balanced","Almost as much air enters as leaves. The amount of air stays steady, but temperature can still change the pressure."];
  else if(delta>0)
    idea=["The tank is filling","More air enters than leaves. With more molecules hitting the walls, pressure rises if the temperature stays the same."];
  else idea=["The tank is losing air","More air leaves than enters. Turn up the pump to replace it. Compare Air in with To crew."];
  if($("concept").textContent!==idea[0]){
    $("concept").textContent=idea[0];$("why").textContent=idea[1];
  }
  $("speed")?.closest(".control").classList.toggle("highlight",phase==="live" && s.index===0 &&
      ((s.t<8 && s.speed<45) || (f.rush && f.incoming<f.demand-.0004)));
}
$("explain").onclick=()=>{
  const resume=phase==="live", f=rates(s);
  const need=fmt(f.demand*1000,0), net=(f.incoming-f.out-f.lost)*1000;
  const third=[
    ["Help the next crew","Watch for a jump from 5 to 8 g/s. Turn up the pump, then turn it back down when demand drops."],
    ["Prepare for the rush","Ken seals the leak after nine seconds. Open the green outlet to 95% before the crew needs 8 g/s. Then bring the inlet near 70%."],
    ["Prepare for an outage","Try to reach 225 kPa before the pump stops. The tank has to supply the crew on its own for six seconds."],
    ["Watch the temperature","Keep the gas between 10 and 50 °C. Slide toward Cool when the sun comes out. Repair the cooler if it stops."],
    ["Try a test","Close both valves. Move the heater slider to the right. Watch pressure rise even though the mass stays constant."]
  ][s.index];
  const steps=[
    s.index===1?["Match the gold markers","The pump is fixed at 60%. Move the blue inlet to about 80% during the leak. Keep pressure between 190 and 230 kPa."]:
      ["Keep the marker in the green","Aim for 190 to 230 kPa. Tap + on Pump speed if pressure falls. Tap − if it climbs too high."],
    ["Follow the air","The crew needs "+need+" g/s. Your tank is "+(Math.abs(net)<.05?"holding steady.":(net>0?"gaining ":"losing ")+fmt(Math.abs(net))+" g every second.")+" The blue valve lets air in and the green one lets air out."],
    third
  ];
  showDialog("guide",heading("Pip’s flight guide")+'<div class="tutor">'+
    steps.map(([title,body],i)=>'<div class="step"><span>'+(i+1)+'</span><div><strong>'+title+'</strong><p>'+body+'</p></div></div>').join("")+
    '</div><div class="actions"><button id="gotIt" class="primary">'+(resume?"Resume":"Got it")+'</button><button class="more" data-practice>Learn more →</button></div>');
  $("gotIt").onclick=()=>{closeDialog();if(resume)setPhase("live")};
};

document.addEventListener("click",event=>{
  if(!event.target.closest("[data-practice]"))return;
  if(phase==="live")setPhase("paused");
  clearInterval(clockTimer);clockTimer=0;
  audio?.suspend();
  if(window.parent===window)location.assign("http://127.0.0.1:18758/?view=practice");
  else {
    if(modal)closeDialog();
    if($("landing").hidden)$("home").click();
    document.dispatchEvent(new Event("practice"));
  }
});
$("home").onclick=()=>{
  if(phase==="live")setPhase("paused");
  cancelAnimationFrame(flightFrame);
  $("console").hidden=true;$("landing").hidden=false;
  $("launch").lastChild.nodeValue=s.t>0 && phase!=="ended"?"Resume":"Play";
  $("launch").focus({preventScroll:true});
};
$("launch").onclick=()=>{
  $("landing").hidden=true;$("console").hidden=false;
  $("console").classList.add("enter");
  if(!gameSkyReady){drawSky();gameSkyReady=true}
  if(!s || phase==="ended")startOver(0);
  setPhase("live");updateSound();beep([392,523,659]);
  ($("speed") || $("inlet")).focus({preventScroll:true});
  animate(0,rates(s));
};
drawSky(true);
// Paint the second backdrop while the player reads the briefing.
if(window.requestIdleCallback)requestIdleCallback(()=>{
  if(!gameSkyReady){drawSky();gameSkyReady=true}
});
