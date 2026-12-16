const $=id=>document.getElementById(id);
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
const fmt=(n,k=1)=>n.toFixed(k);
const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
const star='<svg viewBox="0 0 32 32" aria-hidden="true"><path class="star" d="M16 2L20.6 11.1 30.7 12.6 23.3 19.7 25 29.7 16 25 7 29.7 8.7 19.7 1.3 12.6 11.4 11.1Z"/></svg>';
$("stars").innerHTML=star.repeat(3);
let seed=32471;
function rand(){seed=seed*16807%2147483647;return seed/2147483647}
function drawSky(cover=false){
  const c=$(cover?"coverSky":"sky"),g=c.getContext("2d"),w=c.width,h=c.height;
  g.scale(w/1200,h/410);
  const bg=g.createLinearGradient(0,0,0,410);
  ["#050d28","#101748","#233b75","#1d3783"].forEach((v,i)=>bg.addColorStop(i/3,v));
  g.fillStyle=bg;g.fillRect(0,0,1200,410);
  function glow(x,y,r,color){
    const grad=g.createRadialGradient(x,y,0,x,y,r);
    grad.addColorStop(0,color);grad.addColorStop(1,"transparent");
    g.fillStyle=grad;g.fillRect(x-r,y-r,r*2,r*2);
  }
  glow(710,120,350,cover?"#734adb99":"#573a9366");glow(160,254,260,"#2674c283");
  if(cover)glow(1100,190,340,"#205bcbaa");
  for(let i=0;i<700;i++){
    const x=rand()*1200,y=rand()*410,r=rand()*(x<700 && y<130 ? .38 : 1);
    g.fillStyle="rgba(220,240,255,"+(.2+.8*r)+")";
    g.beginPath();g.arc(x,y,.2+r*r,0,Math.PI*2);g.fill();
    if(i%31===0 && (x>650 || y>125)){
      glow(x,y,12,"#75c4ff88");g.fillStyle="#ecf9ff";
      g.beginPath();g.moveTo(x,y-5);g.lineTo(x+1,y-1);g.lineTo(x+4,y);g.lineTo(x+1,y+1);g.lineTo(x,y+5);g.lineTo(x-1,y+1);g.lineTo(x-4,y);g.lineTo(x-1,y-1);g.fill();
    }
  }
  // A curved horizon with a thin atmosphere and layers of cloud noise.
  const a=new Float32Array(65536);
  for(let i=0;i<a.length;i++)a[i]=rand();
  function noise(x,y){
    const u=Math.floor(x),v=Math.floor(y),k=(u+v*256)&65535;
    const s=(x-u)**2*(3-2*(x-u)),t=(y-v)**2*(3-2*(y-v));
    return (a[k]*(1-s)+a[(k+1)&65535]*s)*(1-t)+(a[(k+256)&65535]*(1-s)+a[(k+257)&65535]*s)*t;
  }
  const img=g.getImageData(0,0,w,h),d=img.data;
  for(let i=0;i<w;i++){
    const x=i*1200/w,edge=cover?245+.00032*(x-1040)**2:213+.00038*(x-765)**2;
    for(let j=Math.max(0,Math.floor((edge-80)*h/410));j<h;j++){
      const z=j*410/h-edge,k=4*(j*w+i);
      if(z<0){
        const e=Math.exp(z/16),l=Math.exp(z/3);
        d[k]+=32*e+140*l;d[k+1]+=109*e+150*l;d[k+2]+=230*e;
      }else{
        const u=x/67,v=Math.sqrt(z+.1)*.83+x*.002;
        const n=noise(u,v)+.55*noise(u*2,v*2)+.28*noise(u*5,v*5)+.15*noise(u*12,v*12)+.08*noise(u*29,v*29);
        const cloud=clamp((n-1.03)*2,0,.9),air=Math.exp(-z/14),l=Math.exp(-z/3);
        const shade=clamp(1-z/380-.26*Math.abs(x-840)/720,.35,1);
        d[k]=(12+167*cloud+73*air+154*l)*shade;
        d[k+1]=(84+144*cloud+126*air+72*l)*shade;
        d[k+2]=(177+70*cloud+104*air)*shade;
      }
    }
  }
  g.putImageData(img,0,0);
  glow(937,cover?249:222,95,"#89ebffb0");
}

let s, phase="ready", modal="", engineering=false, sound=true, audio, lastFocus;
let best=[0,0,0,0];
try {
  const saved=JSON.parse(localStorage.getItem("orbit-stars-v1"));
  if(Array.isArray(saved)&&saved.length===4&&saved.every(n=>Number.isInteger(n)&&n>=0&&n<=3))best=saved;
} catch {}
function beep(notes){
  if(!sound || !window.AudioContext)return;
  if(!audio)audio=new AudioContext();
  audio.resume();
  notes.forEach((hz,i)=>{
    const t=audio.currentTime+i*.11, osc=audio.createOscillator(),gain=audio.createGain();
    osc.frequency.value=hz;
    gain.gain.setValueAtTime(.001,t);gain.gain.exponentialRampToValueAtTime(.044,t+.016);
    gain.gain.exponentialRampToValueAtTime(.001,t+.23);
    osc.connect(gain).connect(audio.destination);osc.start(t);osc.stop(t+.24);
  });
}
// Draw the opening independently of the flow. An open valve can have
// no pressure difference, and the crew line can be limited by demand.
function positionValve(key, percent){
  const hardware=$(key+"Hardware");
  const fraction=percent/100;
  const edge=16-32*fraction;
  hardware.querySelector(".gate").setAttribute("transform","translate(0 "+edge+")");
  hardware.querySelector(".shut").style.display=percent?"none":"";
  hardware.querySelector(".arc").setAttribute("stroke-dasharray",percent+" 100");
  hardware.querySelector(".knob").setAttribute("transform","rotate("+(270*fraction-135)+")");
  const stream=hardware.querySelector(".stream"), y=(16+edge)/2;
  stream.setAttribute("d","M-36 0C-24 0 -24 "+y+" -13 "+y+"H13C24 "+y+" 24 0 36 0");
  stream.setAttribute("stroke-width",Math.min(6,24*fraction));
}

// The dial and its keyboard-accessible slider use the same five-point steps.
for(const key of ["inlet","outlet"]){
  const dial=$(key+"Hardware").querySelector(".valve-handle"), slider=$(key);
  function turn(event){
    if(slider.disabled)return;
    const {x,y}=new DOMPoint(event.clientX,event.clientY).matrixTransform(dial.getScreenCTM().inverse());
    if(Math.hypot(x,y)<5)return;
    const angle=Math.atan2(x,-y)*180/Math.PI;
    if(Math.abs(angle)>150)return; // Leave the gap between the two stops inactive.
    const percent=clamp(Math.round((angle+135)/13.5)*5,0,100);
    if(+slider.value!==percent){
      slider.value=percent;
      slider.dispatchEvent(new Event("input",{bubbles:true}));
    }
  }
  dial.onpointerdown=event=>{
    if(slider.disabled || !event.isPrimary || event.button!==0)return;
    dial.setPointerCapture(event.pointerId);
    turn(event);
  };
  dial.onpointermove=event=>{if(dial.hasPointerCapture(event.pointerId))turn(event)};
}

function bindControl(node,key){
  const el=$(key),[less,more]=node.querySelectorAll("button");
  const valve=key==="inlet" || key==="outlet";
  el.disabled=!canAdjust(s,key);
  el.value=s[key];
  function sync(){
    if(el.disabled)el.value=s[key];
    s[key]=+el.value;
    const action=key==="thermal"?(s[key]<0?"Cool ":s[key]>0?"Heat ":"Off"):"";
    $(key+"Value").textContent=action+(action==="Off"?"":Math.abs(s[key])+"%");
    el.setAttribute("aria-valuetext",$(key+"Value").textContent);
    el.style.setProperty("--pct",s[key]+"%");
    less.disabled=el.disabled || s[key]<=+el.min;
    more.disabled=el.disabled || s[key]>=+el.max;
    if(valve){
      node.classList.toggle("closed",s[key]===0);
      positionValve(key,s[key]);
    }
  }
  el.oninput=()=>{
    sync();
    showCapacityUntil=key==="outlet"?s.t+3:0;
    paint();
  };
  less.onclick=()=>{el.stepDown();el.oninput()};
  more.onclick=()=>{el.stepUp();el.oninput()};
  sync();
}

let showCapacityUntil=0;
function drawFlowGoal(key,flow,goal){
  const box=$(key+"Goal");
  box.querySelector("b").textContent=fmt(goal*1000)+" g/s";
  box.querySelector(".rail").style.setProperty("--target",100*goal/.014+"%");
  box.querySelector("i").style.width=Math.min(100,100*flow/.014)+"%";
}
function makeControls(){
  $("controls").replaceChildren();
  showCapacityUntil=0;
  $("throttles").hidden=!canAdjust(s,"inlet");
  $("fixedIn").textContent="Inlet · "+s.inlet+"%";
  $("fixedOut").textContent="Outlet · "+s.outlet+"%";
  for(const key of ["inlet","outlet"])bindControl($(key+"Throttle"),key);
  const valvesOnly=!canAdjust(s,"speed");
  $("controls").classList.toggle("valve-goals",valvesOnly);
  if(valvesOnly){
    for(const [key,label] of [["inlet","Inlet target"],["outlet","Crew target"]]){
      const box=document.createElement("div");box.className="flow-goal";box.id=key+"Goal";
      box.innerHTML=label+' <b></b><div class="rail" aria-hidden="true"><i></i></div>';
      $("controls").append(box);
    }
  }
  const deck=[["speed","Pump speed",0,5],["thermal","Cooling / heating",-100,10]];
  for(const [key,label,min,inc] of deck){
    if(!canAdjust(s,key))continue;
    const node=document.createElement("div");node.className="control";
    node.innerHTML='<div><label for="'+key+'">'+label+'</label><output for="'+key+'" id="'+key+'Value"></output></div>'+
      '<section class="gauge"><button aria-label="Decrease '+label+'">−</button>'+
      '<input type="range" min="'+min+'" max="100" step="'+inc+'" id="'+key+'" value="'+s[key]+'">'+
      '<button aria-label="Increase '+label+'">+</button></section>';
    $("controls").append(node);
    bindControl(node,key);
  }
  $("events").hidden=!canAdjust(s,"faults");
  for(const el of document.querySelectorAll("[data-fault]")){
    el.setAttribute("aria-pressed","false");
    el.onclick=()=>{
      const f=el.dataset.fault;s.faults[f]=!s.faults[f];
      el.setAttribute("aria-pressed",s.faults[f]);paint();
    };
  }
}
function setPhase(next){
  phase=next;
  const live=next==="live";
  // Paused flights, menus and the title screen need no simulation loop.
  cancelAnimationFrame(flightFrame);
  last=0;debt=0;
  if(live)flightFrame=requestAnimationFrame(frame);
  $("play").innerHTML='<svg viewBox="0 0 24 24" style="fill:currentColor;stroke:none"><path d="'+
     (live?"M5 3H10V21H5ZM14 3H19V21H14Z":"M5 2L21 12L5 22Z")+'"/></svg>'+
     (live?"Pause":next==="paused"?"Resume":next==="ended"?"Play again":s.index===4?"Start sandbox":"Start mission");
  $("play").classList.toggle("pause",live);
  paint();
}
let equipment=standard;
function startOver(i,parts=equipment){
  if(i>=2)equipment=parts;
  closeDialog();s=newFlight(i,parts);record(s);
  const build=s.build;
  const mission=missions[i];
  $("game").dataset.flight=i;
  $("build").hidden=i<2;
  $("level").textContent=i===4?"FREE FLIGHT":"MISSION 0"+(i+1)+" / 04";
  $("difficulty").dataset.level=mission.level;
  $("difficulty").textContent=mission.label;
  $("name").textContent=mission.name;$("goal").textContent=mission.goal;
  $("tankName").textContent=build.litres+" L AIR";
  const scale=1+(build.litres-100)*.00165;
  $("vessel").setAttribute("transform","translate(0 "+(243*(1-scale))+") scale(1 "+scale+")");
  $("tankTag").setAttribute("transform","translate(0 "+(-100*(scale-1))+")");
  $("scoreboard").hidden=i===4;$("elapsed").hidden=i!==4;
  $("pumpLabel").textContent=!canAdjust(s,"speed")?"PUMP "+s.speed+"%":build.maxPressure>400?"TURBO":"PUMP";
  makeControls();setPhase("ready");
}
function toggle(){
  if(modal)return;
  if(phase==="ended")startOver(s.index);
  setPhase(phase==="live"?"paused":"live");beep(phase==="live"?[392,523]:[330]);
}
$("play").onclick=toggle;$("reset").onclick=()=>startOver(s.index);
$("repair").onclick=()=>{
  if(!canAdjust(s,"repair") || phase!=="live" || !rates(s).cooling)return;
  s.repaired=true;beep([528,660,792]);paint();
};
$("warningIcon").onclick=()=>{
  if(!$("repair").hidden)$("repair").click();
};
document.addEventListener("visibilitychange",()=>{if(document.hidden&&phase==="live")setPhase("paused")});
function coachValves(f,state){
  if(s.outlet===0 || f.out<f.demand-1e-9)
    return f.rush?"More air packs! Open the green outlet to 95% so the crew gets 8 g/s.":"Open the green outlet to at least 60% so Ken gets enough air.";
  if(state==="high")return "Pressure is high. Close the blue inlet a little so the crew can use the extra air.";
  if(state==="low")return "Pressure is low. Open the blue inlet wider to refill the tank.";
  if(phase==="ready")return missions[1].tip;
  if(f.leak){
    if(f.incoming<f.demand+f.lost-.0006)return "Air is escaping! Slide the blue inlet toward 80% while Ken patches the leak.";
    if(s.outlet<90)return "Ken is sealing the leak. Open the green outlet to 95% before more crew arrive.";
    return "Ken will finish in "+Math.ceil(leakEnd-s.t)+" s. Keep the inlet near its gold mark.";
  }
  if(f.rush && s.outlet<90)return "Open the green outlet to 95% so the crew can keep getting 8 g/s.";
  if(f.rush)return "Leak sealed! Set the blue inlet near 70% to match the crew’s 8 g/s.";
  if(s.t>=surgeEnd)return "Demand is back to 5 g/s. Bring the blue inlet back to 45%.";
  if(Math.abs(f.incoming-f.demand)>.0008)return "Move the blue inlet toward 45% so the two flow rates match.";
  return "Both flows look good. When the leak starts, open the blue inlet to replace the lost air.";
}
function coach(f,state){
  if(phase==="paused")return "Paused. Set your controls, then press Resume.";
  if(s.p<10)return "Almost empty! The sandbox stopped below 10 kPa. Press Play again to refill the tank.";
  if(phase==="ended")return summary();
  if(s.index===1)return coachValves(f,state);
  if(s.index!==4 && f.cooling)return "The cooler is down! Repair it, then slide the temperature control toward Cool.";
  if(f.power)return s.index===2?"No power! The tank is supplying the crew. Pump returns in "+Math.ceil(18-s.t)+" s.":"The pump is offline. The crew is using stored air.";
  if(s.outlet===0)return "The outlet is closed. Tap + by the green valve to send air to the crew.";
  if(state==="starved")return s.index===0?"Raise the pump speed to build enough pressure for the crew.":"The crew needs more air. Tap + by the green outlet valve.";
  if(state==="hot")return "Too hot! Slide the cooling control to the left.";
  if(state==="cold")return "Too cold! Reduce cooling or add some heat.";
  if(s.inlet===0)return "The inlet is closed. Tap + by the blue valve to fill the tank.";
  if(state==="low")return s.index===0?"Pressure is low. Press + to speed up the pump.":"Pressure is low. Turn up the pump or open the inlet valve.";
  if(state==="high")return "Pressure is high. Turn down the pump and let the crew use the stored air.";
  if(s.index===2 && s.t<12)return "Pump outage in "+Math.ceil(12-s.t)+" s. Aim for 225 kPa before it cuts out.";
  if(f.solar && !f.cooling)return "Sunlight is heating the tank. Try cooling at "+(s.build.cooler===1.5?80:50)+"% and watch the temperature.";
  if(s.t<showCapacityUntil && f.outCapacity>f.demand+.00005)
    return "The outlet can pass "+fmt(f.outCapacity*1000)+" g/s. The crew only needs "+fmt(f.demand*1000,0)+" g/s right now.";
  if(s.p>=222 && f.dU>0.15)return "Pressure is climbing. Ease off the pump to stay in the green.";
  const turbo=s.build.maxPressure>400;
  if(f.rush && f.incoming<f.demand-.0004)return "The crew needs more air! "+
    (s.inlet<70?"Open the inlet valve wider.":"Try increasing pump speed to "+(turbo?45:60)+"%.");
  if(f.rush)return "More packs are filling. Match the air going in to the air going out.";
  if(s.p<200 && f.dU<0)return "Pressure is falling. Nudge the pump up before the marker leaves the green.";
  if(s.index===0 && s.t>=21 && f.incoming>f.out+.0004)return "The packs are full. Lower the pump toward "+(turbo?35:45)+"% as demand drops.";
  if(phase==="ready")return missions[s.index].tip;
  if(s.index===0 && s.t<8 && s.speed<45)return "Tap + on Pump speed to reach 45%. Replace the air Ken is using.";
  if(s.index===0 && s.t<8)return "More crew arrive in "+Math.ceil(8-s.t)+" s. Get ready to turn up the pump.";
  if(s.index===4)return missions[4].tip;
  return "Nice work! Keep the marker in the green and the air flowing.";
}
function summary(){
  if(!score(s).fixed)return "Repair the cooler before time runs out.";
  if(s.good/s.t>=.97)return "Excellent balance! Your crew had a steady air supply.";
  const causes={low:s.index===1?"Open the blue inlet sooner when the leak starts.":"Turn the pump up earlier when demand rises.",
    high:s.index===1?"Reduce the inlet opening once the leak stops.":"Reduce pump speed sooner when demand falls.",
    starved:s.index===0?"Increase pump speed when more crew arrive.":"Open the green outlet wider so the crew gets enough air.",hot:"Start cooling as soon as the station enters sunlight.",
    cold:"Ease off the cooler after the station leaves sunlight."};
  return causes[Object.keys(causes).sort((a,b)=>s[b]-s[a])[0]];
}
function paint(){
  const m=missions[s.index],f=rates(s),state=condition(s,f),sc=score(s);
  const warn=state!=="good" || f.leak || f.cooling || f.power;
  $("time").textContent=m.time?Math.ceil(m.time-s.t)+"s":"∞";
  $("arc").style.strokeDashoffset=m.time?100*s.t/m.time:0;
  $("points").textContent=sc.points;
  $("elapsed").textContent=Math.floor(s.t)+" s";
  [...$("stars").children].forEach((e,i)=>e.firstChild.classList.toggle("lit",i<sc.stars));
  const measure=(id,value,unit)=>{
    const field=$(id);
    if(!field.firstChild)field.innerHTML=value+' <small>'+unit+'</small>';
    else if(field.firstChild.nodeValue!==value+" ")field.firstChild.nodeValue=value+" ";
  };
  measure("airIn",fmt(f.incoming*1000),"g/s");
  if(!canAdjust(s,"speed")){
    drawFlowGoal("inlet",f.incoming,f.demand+f.lost);
    drawFlowGoal("outlet",f.out,f.demand);
  }
  const short=f.demand-f.out;
  let sent=fmt(f.out*1000);
  if(short>1e-9 && short<.00005){
    sent=short<.000005 ? "＜"+fmt(f.demand*1000) : fmt(f.out*1000,2);
  }
  measure("airOut",sent,"g/s");
  measure("temp",fmt(s.T-273.15),"°C");measure("mass",fmt(s.m,3),"kg");
  $("pressure").firstChild.nodeValue=state==="low"?Math.floor(s.p):state==="high"?Math.ceil(s.p):Math.round(s.p);
  $("pressure").setAttribute("font-size",s.p>=999.5?39:51);
  $("needle").setAttribute("transform","translate("+clamp(600+2.24*(s.p-210),489,711)+" 0)");
  const status={good:"On target",low:"Too low",high:"Too high",hot:"Too hot",cold:"Too cold",starved:"Low flow"}[state];
  $("pressureName").textContent=state==="good"?"TANK PRESSURE":status.toUpperCase();
  $("pressureName").setAttribute("fill",state==="good"?"#bceeff":"#ffd28c");
  $("range").setAttribute("fill",state==="good"?"#77ffc4":"#ffeabc");
  $("rig").setAttribute("aria-label","Tank pressure "+Math.round(s.p)+" kPa. "+status+". Goal 190 to 230 kPa.");
  $("flowLabel").textContent=f.leak?"LEAK • "+fmt(f.lost*1000)+" g/s":f.power?"PUMP OFFLINE":f.cooling?"COOLER OFFLINE":
      (f.rush?"RUSH • ":"CREW NEEDS ")+fmt(f.demand*1000,0)+" g/s";
  $("flowLabel").setAttribute("fill",warn || f.rush?"#ffd36b":"#83edff");
  $("mobileStatus").textContent=status+" · 190–230 kPa";
  $("mobileStatus").style.color=state==="good"?"var(--mint)":"var(--gold)";
  $("mobileNeed").textContent="Crew needs "+fmt(f.demand*1000,0)+" g/s";
  $("motorLights").setAttribute("color",f.power || !s.speed?"#ff735d":"#69f6d3");
  $("crewLight").setAttribute("stroke",warn?"#ffaf53":"#6bffd0");
  $("pilot").dataset.alert=String(warn);
  $("escapes").style.display=f.leak?"":"none";
  $("storm").setAttribute("opacity",f.solar?1:0);
  $("warningIcon").style.display=f.power || f.cooling?"":"none";
  $("warningIcon").setAttribute("transform",f.power?"translate(127 242)":"translate(760 173)");
  $("snowflake").style.display=f.power?"none":"";
  $("lightning").style.display=f.power?"":"none";
  $("thermalLights").style.display=s.thermal && !(f.cooling&&s.thermal<0)?"":"none";
  $("thermalLights").setAttribute("color",s.thermal>0?"#ffa04a":"#89faff");
  $("glow").setAttribute("fill",s.T>highT?"#ff9853":"#0bcffe");
  $("glow").setAttribute("opacity",clamp((s.p-100)/770,.02,.38));
  $("guide").classList.toggle("alert",warn);
  const msg=coach(f,state);
  updateLesson(f,state);
  if($("message").textContent!==msg)$("message").textContent=msg;
  $("repair").hidden=!canAdjust(s,"repair") || !f.cooling || phase!=="live";
  $("warningIcon").style.cursor=$("repair").hidden?"default":"pointer";
  $("repair").textContent="Fix cooler";
  if(engineering)instruments(f);
  if(reduced || phase!=="live") animate(0,f);
}
function chart(id,col,lo,hi,color){
  const c=$(id),ctx=c.getContext("2d");
  const width=Math.max(300,c.clientWidth)*2;
  if(c.width!==width || c.height!==320){
    c.width=width;c.height=320;ctx.setTransform(2,0,0,2,0,0);
  }else ctx.clearRect(0,0,width/2,160);
  const w=c.width/2-52,h=120,duration=missions[s.index].time||60;
  const start=Math.max(0,s.t-duration),values=s.history.map(v=>v[col]);
  const min=Math.floor((Math.min(lo,...values)-8)/10)*10;
  const max=Math.ceil((Math.max(hi,...values)+8)/10)*10;
  const x=t=>40+w*(t-start)/duration,y=v=>12+h*(max-v)/(max-min);
  ctx.fillStyle="#19514f";ctx.fillRect(40,y(hi),w,y(lo)-y(hi));
  ctx.font="12px Segoe UI, sans-serif";ctx.fillStyle="#d0ddff";
  for(const v of [max,hi,lo,min]){
    ctx.fillText(fmt(v,0),6,y(v)+4);ctx.fillStyle="#5c7092";ctx.fillRect(40,y(v),w,.6);ctx.fillStyle="#d0ddff";
  }
  ctx.fillText(fmt(start,0)+" s",40,152);ctx.textAlign="right";ctx.fillText(fmt(start+duration,0)+" s",40+w,152);
  ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();
  s.history.forEach(v=>ctx.lineTo(x(v[0]),y(v[col])));ctx.stroke();
  ctx.fillStyle=color;ctx.beginPath();ctx.arc(x(s.t),y(col===1?s.p:s.T-273.15),3.5,0,7);ctx.fill();
}
function instruments(f){
  chart("pChart",1,lowP,highP,"#68deff");chart("tChart",2,10,50,"#ffb37d");
  $("numbers").innerHTML=
    '<div><strong>dm/dt = ṁᵢₙ − ṁₒᵤₜ − ṁₗₑₐₖ = '+fmt(1000*(f.incoming-f.out-f.lost),2)+' g/s</strong>'+
    '<p>Supply '+fmt(f.power?0:f.source,0)+' kPa · Air in '+fmt(f.incoming*1000,2)+' g/s · Crew '+fmt(f.out*1000,2)+' of '+fmt(f.demand*1000,1)+' g/s · Leak '+fmt(f.lost*1000,2)+' g/s</p></div>'+
    '<div><strong>dU/dt = Q̇ + ṁᵢₙ cₚ Tᵢₙ − (ṁₒᵤₜ + ṁₗₑₐₖ) cₚ T = '+fmt(f.dU,3)+' kW</strong>'+
    '<p>Heat rate '+fmt(f.heat,3)+' kW · Internal energy '+fmt(s.U,2)+' kJ · Temperature '+fmt(s.T,2)+' K</p></div>'+
    '<div><strong>P = mRT/V = '+fmt(s.p,2)+' kPa</strong><p>Tank '+s.build.litres+' L · R = '+fmt(AIR.R,4)+' kJ/(kg·K) · cₚ = '+fmt(AIR.cp,4)+' kJ/(kg·K) · cᵥ = '+fmt(AIR.cv,4)+' kJ/(kg·K) · Valve bore '+fmt(AIR.bore*1000,0)+' mm · Cᴅ = '+AIR.cd+'</p></div>';
}
function toggleEngineering(){
  engineering=!engineering;$("engineering").hidden=!engineering;
  $("learn").setAttribute("aria-pressed",engineering);
  paint();
  if(engineering){
    setTimeout(()=>$("engineering").scrollIntoView({block:"nearest",behavior:reduced?"auto":"smooth"}),150);
  }
}
$("learn").onclick=toggleEngineering;$("fold").onclick=toggleEngineering;
function closeDialog(){
  if(!modal)return;
  modal="";$("dialog").hidden=true;$("console").inert=false;$("landing").inert=false;
  if(lastFocus?.isConnected)lastFocus.focus({preventScroll:true});
}
function showDialog(type,html){
  if(phase==="live")setPhase("paused");
  if(!modal)lastFocus=document.activeElement;
  modal=type;$("dialog").hidden=false;$("console").inert=true;$("landing").inert=true;
  $("modal").innerHTML=html;
  $("game").style.setProperty("--modal-height",($("modal").offsetHeight+36)+"px");
  if($("close"))$("close").onclick=closeDialog;
  $("modal").querySelector("button").focus({preventScroll:true});
}
function heading(title){
  return '<div class="overlay-head"><h2 id="dialogTitle">'+title+'</h2><button id="close" class="close" aria-label="Close">✕</button></div>';
}
$("choose").onclick=()=>{
  showDialog("missions",heading("Choose a mission")+
   '<p>Earn one point for each 1% of the mission on target. Get a star at 70, 85 and 97 points. Finish any repairs to win.</p>'+
   '<div class="cards">'+missions.map((m,i)=>'<button class="'+(i===s.index?"chosen":"")+'"><b>'+(i===4?"∞":"0"+(i+1))+'</b><span>'+m.name+
     '<small>'+m.level+(m.time?" · "+m.time+" s":" · No timer")+' · '+m.label+'</small></span>'+
     '<em>'+(i===4?"":"★".repeat(best[i])+"☆".repeat(3-best[i]))+'</em></button>').join("")+'</div>'+
     '<p>Each flight starts with a fresh tank. Customize your equipment from mission 3 onward.</p>');
  $("modal").querySelectorAll(".cards button").forEach((b,i)=>b.onclick=()=>startOver(i));
};
$("build").onclick=()=>{
  const draft={...s.build};
  const parts=[
   ["litres","Air tank",[[70,"70 L","Quick response"],[100,"100 L","Balanced"],[150,"150 L","More reserve"]]],
   ["maxPressure","Compressor",[[400,"Standard","400 kPa max"],[490,"Turbo","490 kPa max"]]],
   ["cooler","Cooler · Solar storm and sandbox",[[1.5,"Compact","1.5 kW"],[2.5,"Heavy duty","2.5 kW"]]]
  ];
  showDialog("workshop",heading("Station workshop")+'<p>A larger tank stores more air and reacts more slowly. A stronger pump fills it faster at the same speed setting.</p>'+
    parts.map(([key,label,opts])=>'<h3>'+label+'</h3><div class="choice">'+
    opts.map(([value,title,desc])=>'<button data-key="'+key+'" data-value="'+value+'">'+title+'<small>'+desc+'</small></button>').join("")+'</div>').join("")+
    '<div class="actions"><button id="apply" class="primary">Build &amp; reset</button><button id="defaults">Use standard parts</button></div>');
  const selections=$("modal").querySelectorAll("[data-key]");
  function highlight(){selections.forEach(b=>b.setAttribute("aria-pressed",draft[b.dataset.key]===+b.dataset.value))}
  selections.forEach(b=>b.onclick=()=>{draft[b.dataset.key]=+b.dataset.value;highlight()});
  highlight();$("defaults").onclick=()=>{Object.assign(draft,standard);highlight()};
  $("apply").onclick=()=>{beep([330,494]);startOver(s.index,draft)};
};
function finish(){
  setPhase("ended");
  const sc=score(s);
  best[s.index]=Math.max(best[s.index],sc.stars);
  try{localStorage.setItem("orbit-stars-v1",JSON.stringify(best))}catch{}
  beep(sc.stars?[392,523,659,784]:[392,330]);
  const portrait=sc.stars?$("successMessage").innerHTML:
    '<svg class="portrait" viewBox="-104 -113 208 161" aria-label="Astronaut Ken"><use href="#kenHelmet"/></svg>';
  showDialog("result",'<div id="result" data-alert="'+!sc.stars+'"><div class="micro">'+missions[s.index].name+'</div>'+
    portrait+
    '<div>'+star.repeat(3)+'</div><h2 id="dialogTitle">'+(sc.stars?(s.index===0?"Ken is safe!":"Crew supplied!"):"Give it another go")+'</h2>'+
    '<p>'+summary()+'</p><dl class="results"><div><dt>Points</dt><dd>'+sc.points+'/100</dd></div>'+
    '<div><dt>On target</dt><dd>'+fmt(s.good)+' s</dd></div><div><dt>Air sent</dt><dd>'+fmt(s.delivered*1000,0)+' g</dd></div></dl>'+
    '<p>Stay on target for 70% of the flight'+(canAdjust(s,"repair")?' and repair the cooler':'')+' to win. Earn extra stars at 85% and 97%.</p>'+
    '<div class="actions"><button class="primary" id="advance">'+(sc.stars?(s.index===3?"Open sandbox":"Next mission"):"Try again")+'</button>'+
    (sc.stars?'<button id="again">Retry</button>':'')+'<button id="review">Review flight</button><button class="more" data-practice>Learn more →</button></div></div>');
  $("result").querySelectorAll(".star").forEach((el,i)=>el.classList.toggle("lit",i<sc.stars));
  if(sc.stars)speakPraise();
  $("advance").onclick=()=>startOver(s.index+(sc.stars?1:0));
  if($("again"))$("again").onclick=()=>startOver(s.index);
  $("review").onclick=()=>{closeDialog();if(!engineering)toggleEngineering()};
}
document.addEventListener("keydown",e=>{
  if(modal){
    if(e.key==="Escape"){
      const dismiss=$("modal").querySelector("#audioDone, #gotIt");
      if(dismiss)dismiss.click();else closeDialog();
    }
    if(e.key==="Tab"){
      const buttons=$("modal").querySelectorAll("button");
      const target=e.shiftKey?buttons[0]:buttons[buttons.length-1];
      if(document.activeElement===target){e.preventDefault();(e.shiftKey?buttons[buttons.length-1]:buttons[0]).focus()}
    }
  }else if(e.code==="Space" && e.target.tagName!=="BUTTON" && e.target.tagName!=="SUMMARY"){
    if(!$("landing").hidden){e.preventDefault();$("launch").click();return}
    e.preventDefault();if(!e.repeat)toggle();
  }
});
// Ambient motion and port tracers are separate. An isolated tank still
// contains moving molecules, but has no directed inlet or outlet stream.
const groups=["#d5fbff","#77e3ff","#3aa8e4","#92caff","#aafffc"];
$("tracers").innerHTML=groups.map((c,i)=>'<path stroke="'+c+'" stroke-width="'+(i===0?3:2.2)+'" opacity="'+(.86-i*.09)+'"/>').join("");
let particles=Array.from({length:510},(_,i)=>({x:rand()*500,y:rand()*168-84,v:rand()*.85+.4,sign:i%2?1:-1,offset:rand()*6.28}));
let rot=0,offsetIn=0,offsetOut=0,travel=0,elapsed=0;
const inStream=$("inletHardware").querySelector(".stream");
const outStream=$("outletHardware").querySelector(".stream");
function arrows(x,offset,rate){
  let path="";
  if(rate>1e-8)for(let j=0;j<6;j++){
    const pos=x+((offset+24*j)%144);
    path+="M"+fmt(pos)+" 238l6 5-6 5";
  }
  return path;
}
function animate(dt,f){
  elapsed+=dt;
  rot=(rot+(f.power?0:s.speed*5*dt))%360;
  // Repeat on a whole number of both arrow cycles (144) and gate dashes (13).
  offsetIn=(offsetIn+dt*f.incoming*11200)%(144*13);
  offsetOut=(offsetOut+dt*f.out*11200)%(144*13);
  travel+=dt*10400*(f.incoming+f.out);
  $("fan").setAttribute("transform","rotate("+rot+")");
  $("pipeIn").setAttribute("d",arrows(190,offsetIn,f.incoming));
  $("pipeOut").setAttribute("d",arrows(858,offsetOut,f.out));
  inStream.style.display=f.incoming>0?"":"none";
  outStream.style.display=f.out>0?"":"none";
  inStream.setAttribute("stroke-dashoffset",-offsetIn);
  outStream.setAttribute("stroke-dashoffset",-offsetOut);
  $("drift").setAttribute("transform","translate("+Math.sin(elapsed*.34)*14+" "+Math.sin(elapsed*.55)*6+")");
  $("pilot").setAttribute("transform","translate(0 "+Math.sin(elapsed*2)*2.5+")");
  $("puff").setAttribute("stroke-dashoffset",elapsed*100);
  const paths=groups.map(()=>"");
  const count=clamp(Math.round(s.m*1490),1,particles.length);
  for(let i=0;i<count;i++){
    const a=particles[i];
    const rate=(f.incoming*(1-a.x/500)+f.out*a.x/500);
    const speed=rate*6800*a.v;
    a.x=(a.x+500+dt*(speed+5*a.sign))%500;
    const y=243+a.y+Math.sin(elapsed*a.v+a.offset)*6;
    paths[i%5]+="M"+fmt(350+a.x)+" "+fmt(y)+"h"+fmt(.1+speed*.035);
  }
  paths.forEach((path,i)=>$("tracers").children[i].setAttribute("d",path));
  let wind="";
  for(let i=0;i<100;i++){
    const inlet=i%2===0,flow=inlet?f.incoming:f.out;
    if(flow<.0001)continue;
    const u=((travel*(inlet?1:1.15)+i*33.71)%130)/130;
    const x=inlet?352+u*130:718+u*130;
    const slope=(inlet?1:-1)*.39*Math.sin(i*31.3);
    const y=243+(inlet?u*130:(u-1)*130)*slope;
    const l=clamp(flow*900,2,10);
    wind+="M"+fmt(x)+" "+fmt(y)+"l"+fmt(l)+" "+fmt(l*slope);
  }
  $("wind").setAttribute("d",wind);
}
let last=0,debt=0,paintAt=0,animateAt=0,flightFrame=0;
function frame(now){
  if(!$("landing").hidden){last=0;debt=0;return}
  const dt=last?Math.min(.25,(now-last)/1000):0;last=now;
  if(phase==="live"){
    debt+=dt;
    while(debt>=DT){
      const was=rates(s);step(s);debt-=DT;
      const f=rates(s);
      if((f.power&&!was.power)||(f.leak&&!was.leak)||(f.cooling&&!was.cooling)||(f.rush&&!was.rush))beep([660,492]);
      if(s.p<10){setPhase("ended");break}
      if(score(s).done){finish();break}
    }
    if(now-paintAt>=95){paintAt=now;paint()}
  }else debt=0;
  if(!reduced && now-animateAt>=32 && phase==="live"){
    animate(Math.min((now-animateAt)/1000,.08),rates(s));animateAt=now;
  }
  if(phase==="live")flightFrame=requestAnimationFrame(frame);
}
