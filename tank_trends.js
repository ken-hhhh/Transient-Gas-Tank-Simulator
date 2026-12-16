// The rig, instruments, score and plots share the same playback cursor.
const {frameReadings, series, autoplay, duration, cng} = config;
const graph = document.getElementById("receiver-trends");
const panel = graph.closest(".tank-display");
const timeline = panel.querySelector("input[type=range]");
const playButton = panel.querySelector('[data-control="play"]');
const pauseButton = panel.querySelector('[data-control="pause"]');
const score = panel.querySelector(".tank-score");
const instrument = panel.querySelector(".tank-instrument");
const fields = [...panel.querySelectorAll("[data-reading]")];
let activeFrame = 0;

function showFrame(index) {
    activeFrame = index;
    const reading = frameReadings[index];
    timeline.value = index;
    timeline.setAttribute("aria-valuetext", reading.time);
    for (const field of fields) {
        field.textContent = reading[field.dataset.reading];
    }
    if (score) score.dataset.status = reading.status;
    panel.dispatchEvent(new CustomEvent("tank-frame-change", {detail: reading}));
    if (instrument) {
        instrument.dataset.state = reading.instrument_state;
        instrument.style.setProperty("--meter-level", reading.instrument_percent + "%");
        instrument.style.setProperty("--meter-angle", reading.instrument_angle + "deg");
        instrument.style.setProperty("--meter-fraction", reading.instrument_fraction);
    }
}

function setPlaying(playing) {
    playButton.disabled = playing;
    panel.dispatchEvent(new CustomEvent("tank-play-state", {detail: playing}));
    pauseButton.disabled = !playing;
    playButton.textContent = !playing && activeFrame === frameReadings.length - 1 ? "Replay" : "Play";
}

// Each sample contains elapsed seconds, pressure and temperature.
// CNG adds a fourth column for the commanded inlet mass flow.
const ctx = graph.getContext("2d");
const first = series[0][0], end = series[series.length-1][0];
const spanTime = end-first || 180;
const curves = [1,2].map(column => {
    const values = series.map(row => row[column]);
    const lo = Math.min(...values), hi = Math.max(...values);
    const pad = Math.max((hi-lo)*0.08, Math.abs(lo)*0.001, 0.01);
    if(cng){
        if(column===1)return {values,lo:0,span:Math.max(24,hi+.5),color:cng.accent};
        const minT = Math.min(-10,lo-4);
        return {values,lo:minT,span:Math.max(50,hi+5)-minT,
                color:cng.accent==="#ffb479"?"#69d5ff":"#ffc48a"};
    }
    return {values, lo:lo-pad, span:hi-lo+2*pad, color:column===1?"#79e4ca":"#ffc48a"};
});
let width, height, left, right, hover = null;
const topY = 32, bottom = 153, floorY = cng ? 250 : bottom;
const timeX = t => left + (right-left)*(t-first)/spanTime;
const x = i => timeX(series[i][0]);

function line(x1,y1,x2,y2,color="#263b47"){
    ctx.strokeStyle = color; ctx.beginPath();
    ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke();
}
function draw() {
    if(!width)return;
    ctx.clearRect(0,0,width,height);
    ctx.font = "12px system-ui";
    ctx.fillStyle = "#bcd1e0";
    ctx.textAlign = "center";
    const divisions = width<500 ? 2 : 5;
    for(let n=0; n<=divisions; n++){
        const sec = first+spanTime*n/divisions;
        line(timeX(sec),topY,timeX(sec),floorY);
        ctx.fillText(+sec.toFixed(2),timeX(sec),floorY+18);
    }
    ctx.fillText("Simulation time (s)",width/2,floorY+36);
    for(let n=0; n<=4; n++){
        const y = topY+(bottom-topY)*n/4;
        line(left,y,right,y);
    }
    const focus = hover===null ? activeFrame : Math.min(activeFrame,hover);
    if(hover!==null)line(x(focus),topY,x(focus),floorY,"#879ca9");
    if(cng){
        ctx.setLineDash([4,4]);
        const limitY = bottom-(bottom-topY)*cng.limit/curves[0].span;
        line(left,limitY,right,limitY,"#df8790");
        if(series.length>1)line(timeX(cng.cutoff),topY,timeX(cng.cutoff),floorY,"#718397");
        ctx.setLineDash([]);
        ctx.textAlign="left";ctx.fillStyle="#74d8bd";
        ctx.fillText("Inlet flow  "+series[focus][3]+" g/s",2,179);
        ctx.textAlign="right";ctx.fillStyle="#df8790";
        ctx.fillText("Limit  "+cng.limit+" MPa",width-2,179);
        const fy = i => floorY-series[i][3]/3;
        ctx.fillStyle="#74d8bd";
        for(const flow of [0,90,180]){
            line(left,floorY-flow/3,right,floorY-flow/3);
            ctx.fillText(flow,left-6,floorY-flow/3+4);
        }
        ctx.strokeStyle="#74d8bd";ctx.lineWidth=2;
        ctx.beginPath();ctx.moveTo(x(0),fy(0));
        for(let i=1;i<=activeFrame;i++){
            ctx.lineTo(x(i),fy(i-1));ctx.lineTo(x(i),fy(i));
        }
        ctx.stroke();ctx.lineWidth=1;
        ctx.beginPath();ctx.arc(x(focus),fy(focus),3.2,0,Math.PI*2);ctx.fill();
    }
    curves.forEach(({lo,span,values,color},c)=>{
        const y = i => bottom-(bottom-topY)*(values[i]-lo)/span;
        ctx.textAlign = c?"right":"left";
        ctx.fillStyle = color;
        const title = width<400 ? (c?"T":"P") : (c?"Temperature":"Pressure");
        const unit = cng ? (c?" °C":" MPa") : (c?" K":" kPa");
        ctx.fillText(title+"  "+values[focus].toFixed(2)+unit,c?width-2:2,16,width/2-4);
        ctx.textAlign = c?"left":"right";
        const places = Math.min(4, Math.max(0,Math.ceil(Math.log10(8/span))));
        for(let n=0; n<=4; n++){
            const value = lo+span*n/4;
            ctx.fillText(value.toFixed(places),c?right+6:left-6,bottom-(bottom-topY)*n/4+4,left-7);
        }
        ctx.strokeStyle = color;ctx.lineWidth = 2.2;
        ctx.beginPath();
        for(let i=0;i<=activeFrame;i++)ctx.lineTo(x(i),y(i));
        ctx.stroke();ctx.lineWidth = 1;
        ctx.beginPath();ctx.arc(x(focus),y(focus),3.2,0,Math.PI*2);ctx.fill();
    });
}
new ResizeObserver(()=>{
    width = graph.clientWidth; height = graph.clientHeight;
    const ratio = Math.min(2,window.devicePixelRatio||1);
    graph.width = width*ratio;graph.height = height*ratio;
    ctx.setTransform(ratio,0,0,ratio,0,0);
    left = width<400 ? 45 : 63;right = width-left;
    draw();
}).observe(graph);
graph.addEventListener("pointermove",event=>{
    const px = event.offsetX;
    hover = 0;
    while(hover<activeFrame && (x(hover)+x(hover+1))/2<px)hover++;
    graph.title = frameReadings[hover].time;
    draw();
});
graph.addEventListener("pointerleave",()=>{hover=null;draw()});
if(!timeline)return; // A preview has just one state.
let timer;
function pause() {
    clearTimeout(timer);
    setPlaying(false);
}
function play() {
    if(activeFrame===series.length-1)showFrame(0);
    setPlaying(true);
    const start = performance.now(), t0 = series[activeFrame][0];
    const scale = 1000 * duration / spanTime;
    function tick(){
        const elapsed = performance.now()-start;
        let i = activeFrame;
        while(i+1<series.length && (series[i+1][0]-t0)*scale<=elapsed)i++;
        if(i!==activeFrame)showFrame(i);
        if(i===series.length-1)return pause();
        timer = setTimeout(tick, Math.max(1,(series[i+1][0]-t0)*scale-elapsed));
    }
    tick();
}
panel.addEventListener("tank-frame-change",draw);
playButton.addEventListener("click",play);
pauseButton.addEventListener("click",pause);
timeline.addEventListener("input",()=>{showFrame(+timeline.value);pause()});
if(autoplay)requestAnimationFrame(play);
