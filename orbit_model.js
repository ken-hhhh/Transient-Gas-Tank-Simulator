// Air in kPa, m³, kg, K and kJ. Mirror the Python receiver in real time.
const AIR = __AIR__;
const DT = 0.02;
const leakStart=9, leakEnd=18, surgeEnd=30;
const missions = [
  {name:"Air for Ken", level:"Beginner", time:30, speed:40,
   controls:["speed"], label:"Pump only",
   goal:"Use the pump to keep the pressure in the green while Ken refills his air pack.",
   tip:"The valves are set for you. Tap + on Pump speed to reach 45%, then start."},
  {name:"A tiny leak", level:"Explorer", time:35, speed:60, inlet:45, outlet:60,
   controls:["inlet","outlet"], label:"Valves only",
   goal:"Keep air flowing with the two valves while Ken patches a leak.",
   tip:"The pump stays at 60%. Use the blue inlet to fill the tank and the green outlet to supply Ken."},
  {name:"Lights out", level:"Pilot", time:40, speed:45,
   controls:["speed","inlet","outlet"], label:"Pump + valves",
   goal:"Store enough air to ride out a six-second pump outage.",
   tip:"The pump stops at 12 s. Build up pressure near the top of the green zone."},
  {name:"Solar storm", level:"Engineer", time:45, speed:45,
   controls:["speed","inlet","outlet","thermal","repair"], label:"Cooling + repairs",
   goal:"Repair the cooler. Keep the tank in the green and between 10 and 50 °C.",
   tip:"Slide toward Cool as the tank heats up. A solar storm will knock out the cooler."},
  {name:"Open orbit", level:"Sandbox", time:0, speed:45,
   controls:["speed","inlet","outlet","thermal","faults"], label:"All controls",
   goal:"Try any combination of equipment, controls and emergencies.",
   tip:"Use the fault switches to test your station. Reset for a fresh tank."}
];
const standard = {litres:100, maxPressure:400, cooler:1.5};
const lowP=190, highP=230, lowT=283.15, highT=323.15;
function canAdjust(s,key){return missions[s.index].controls.includes(key)}
function newFlight(index, build=standard) {
  // The first two flights use the same equipment for every player.
  if(index<2)build=standard;
  const mission=missions[index];
  const {R,cv}=AIR, v=build.litres/1000, m=210*v/(R*300);
  return {index, build:{...build}, v, m, U:m*cv*300, T:300, p:210, ticks:0, t:0,
    speed:mission.speed, inlet:mission.inlet??70, outlet:mission.outlet??95, thermal:0, repaired:false,
    faults:{leak:false, rush:false, power:false, cooling:false},
    good:0, high:0, low:0, starved:0, hot:0, cold:0, delivered:0, history:[]};
}
function valve(up,down,temp,opening) {
  if (opening<=0 || up-down<=up*1e-12) return 0;
  const {R,cp,cv,cd,bore}=AIR, g=cp/cv;
  const r=Math.max(down/up, (2/(g+1))**(g/(g-1)));
  const f=2*g/(g-1)*r**(2/g)*(1-r**((g-1)/g));
  return cd*opening*Math.PI*bore**2/4*up*1000*Math.sqrt(f/(R*1000*temp));
}
function rates(s) {
  const {index:i,t,p,T,build:b}=s, free=i===4;
  // Ken patches the leak automatically. The player balances the two valves.
  const leak=free?s.faults.leak:i===1 && t>=leakStart && t<leakEnd;
  const power=free?s.faults.power:i===2 && t>=12 && t<18;
  const cooling=free?s.faults.cooling:i===3 && t>=14 && !s.repaired;
  const rush=free?s.faults.rush:
    (i===0 && t>=8 && t<21) || (i===1 && t>=leakEnd && t<surgeEnd) ||
    (i===2 && t>=26 && t<35) || (i===3 && t>=22 && t<36);
  // A pressure-controlled compressor and aftercooler feed the inlet.
  // The crew regulator draws at most the requested flow through the outlet.
  const source=100+(b.maxPressure-100)*s.speed/100;
  const demand=rush ? .008 : .005;
  const incoming=power || !s.speed ? 0 : valve(source,p,300,s.inlet/100);
  const outCapacity=valve(p,100,T,s.outlet/100);
  const out=Math.min(demand,outCapacity);
  const lost=leak ? valve(p,0,T,.45) : 0;
  const solar=((i===3 && t>=6 && t<35) || (free && cooling)) ? 1.25 : 0;
  const thermal=s.thermal<0?(cooling?0:b.cooler*s.thermal/100):s.thermal/100;
  // Passive thermal coupling to the 300 K station structure.
  const heat=solar+thermal+.012*(300-T);
  const dU=heat+AIR.cp*(incoming*300-(out+lost)*T);
  return {source,demand,incoming,out,outCapacity,lost,heat,dU,leak,power,cooling,rush,solar};
}
function condition(s,f) {
  if (s.p<lowP) return "low";
  if (s.p>highP) return "high";
  if (s.index>=3 && s.T>highT) return "hot";
  if (s.index>=3 && s.T<lowT) return "cold";
  if (f.out+1e-9<f.demand) return "starved";
  return "good";
}
function record(s) {
  s.history.push([s.t,s.p,s.T-273.15]);
  if(s.history.length>301) s.history.shift();
}
function step(s) {
  // End a prolonged sandbox blowdown before near-vacuum heat transfer
  // makes the explicit energy update ill-conditioned.
  if (s.p<10) return;
  const f=rates(s);
  const state=condition(s,f);
  s[state]+=DT;
  s.delivered+=f.out*DT;
  s.m+=(f.incoming-f.out-f.lost)*DT;
  s.U+=f.dU*DT;
  s.T=s.U/(s.m*AIR.cv);
  s.p=s.m*AIR.R*s.T/s.v;
  s.t=++s.ticks*DT;
  if(s.ticks%10===0) record(s);
}
function score(s) {
  const duration=missions[s.index].time;
  const points=Math.floor(100*s.good/(duration || s.t || 1)+1e-7);
  const fixed=!canAdjust(s,"repair") || s.repaired;
  const done=duration>0 && s.t>=duration;
  const stars=points>=97?3:points>=85?2:points>=70?1:0;
  return {points,done,stars:done && !fixed?0:stars,fixed};
}
