import React from "react";
import { AbsoluteFill, Img, staticFile, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

type Props = {
  title?: string; team?: string; opponent?: string; runs?: number; wickets?: number;
  balls?: number; matchDate?: string; format?: string; durationSeconds?: number; images?: string[];
};
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const safe = (value: unknown, fallback: string) => String(value ?? fallback);

export const CricketStory: React.FC<Props> = (props) => {
  const { fps, width, height } = useVideoConfig();
  const frame = useCurrentFrame();
  const { title = "CRICKET STORY", team = "India", opponent = "Opposition",
    runs = 0, wickets = 0, balls = 0, matchDate = "Historical record",
    format = "Cricket", durationSeconds = 120, images = [] } = props;
  const sceneDuration = Math.max(5, durationSeconds / 7);
  const scene = Math.min(6, Math.floor(frame / (fps * sceneDuration)));
  const local = (frame - scene * fps * sceneDuration) / fps;
  const progress = interpolate(local, [0, 1.1, sceneDuration - 0.8, sceneDuration], [0, 1, 1, 0], clamp);
  const pop = spring({ frame: Math.max(0, frame - scene * fps * sceneDuration), fps, config: { damping: 15, stiffness: 100 } });
  const count = Math.round(runs * interpolate(local, [0.25, 2.4], [0, 1], clamp));
  const overs = balls > 0 ? (balls / 6).toFixed(1) : "N/A";
  const rate = balls > 0 ? (runs / (balls / 6)).toFixed(2) : "N/A";
  const imagePath = images.length ? images[scene % images.length] : undefined;
  const bg = ["#071522", "#0a2330", "#11182b", "#071e25", "#161b2b", "#09251f", "#071522"][scene];
  const accent = ["#6ee7b7", "#f6bd60", "#f28482", "#84a9ff", "#d8a7ff", "#6ee7b7", "#f6bd60"][scene];
  const big = (value: string, sub: string) => <div style={{ textAlign:"center", transform:`translateY(${(1-pop)*38}px) scale(${.92+pop*.08})`, opacity:progress }}>
    <div style={{ fontSize: height > width ? 104 : 132, lineHeight:1.02, fontWeight:950, letterSpacing:-4, color:"#fff", textShadow:"0 12px 42px #0009" }}>{value}</div>
    <div style={{ marginTop:22, fontSize:height>width?26:30, color:accent, fontWeight:800, letterSpacing:4 }}>{sub}</div>
  </div>;
  return <AbsoluteFill style={{ background:bg, color:"#fff", fontFamily:"Arial, 'Noto Sans Devanagari', sans-serif", overflow:"hidden" }}>
    {imagePath ? <Img src={staticFile(imagePath)} style={{position:"absolute",width:"100%",height:"100%",objectFit:"cover",opacity:.28,filter:"saturate(1.25) contrast(1.08)"}} /> : null}
    <svg viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice" style={{position:"absolute",width:"100%",height:"100%"}}>
      <defs>
        <radialGradient id="halo"><stop offset="0" stopColor={accent} stopOpacity=".30"/><stop offset="1" stopColor={accent} stopOpacity="0"/></radialGradient>
        <linearGradient id="pitch"><stop offset="0" stopColor="#155b45"/><stop offset="1" stopColor="#2a9b69"/></linearGradient>
      </defs>
      <circle cx={scene===2?1480:scene===4?450:960} cy="520" r={scene===2?560:470} fill="url(#halo)"/>
      {Array.from({length:18}).map((_,i)=><path key={i} d={`M ${i*120-80} 0 L ${i*120+260} 1080`} stroke="#fff" strokeOpacity=".035" strokeWidth="2"/>)}
      {scene===0 && <g>
        <ellipse cx="960" cy="850" rx="650" ry="170" fill="url(#pitch)" opacity=".8"/>
        <path d="M760 670 L1160 670 L1100 980 L820 980Z" fill="#c8a477" stroke="#f3dbb3" strokeWidth="8"/>
        {Array.from({length:3}).map((_,i)=><rect key={i} x={900+i*40} y="800" width="12" height="110" fill="#fff0d2"/>)}
        <circle cx={interpolate(frame,[0,80,160,240],[160,700,1200,1740],clamp)} cy={interpolate(frame,[0,80,160,240],[760,280,650,400],clamp)} r="34" fill="#e34f45" stroke="#fff" strokeWidth="7"/>
      </g>}
      {scene===1 && <g>
        <path d="M250 540 H1670" stroke="#fff" strokeOpacity=".18" strokeWidth="3" strokeDasharray="12 14"/>
        <circle cx="520" cy="540" r="180" fill="#6ee7b7" fillOpacity=".10" stroke="#6ee7b7" strokeWidth="5"/>
        <circle cx="1400" cy="540" r="180" fill="#f6bd60" fillOpacity=".10" stroke="#f6bd60" strokeWidth="5"/>
        <path d="M720 540 H1200" stroke={accent} strokeWidth="9" strokeLinecap="round"/>
        <path d="M1160 505 L1210 540 L1160 575" stroke={accent} strokeWidth="9" fill="none"/>
      </g>}
      {scene===2 && <g>
        {[0,1,2,3,4].map(i=><rect key={i} x={410+i*220} y={850-(i+1)*100} width="150" height={(i+1)*100} rx="16" fill={accent} opacity={.18+i*.13}/>)}
        <path d="M350 850 H1570" stroke="#fff" strokeOpacity=".45" strokeWidth="4"/>
      </g>}
      {scene===3 && <g>
        <circle cx="960" cy="560" r="260" fill="none" stroke="#fff" strokeOpacity=".14" strokeWidth="34"/>
        <circle cx="960" cy="560" r="260" fill="none" stroke={accent} strokeWidth="34" strokeLinecap="round" strokeDasharray={1634*Math.min(1,runs/700)} transform="rotate(-90 960 560)"/>
        <circle cx="960" cy="560" r="180" fill="#fff" fillOpacity=".035"/>
      </g>}
      {scene===4 && <g>
        {Array.from({length:10}).map((_,i)=><g key={i} transform={`translate(${390+i*128},520)`}>
          <rect y="-95" width="24" height="190" rx="8" fill={i<wickets?"#f28482":"#fff"} opacity={i<wickets?1:.18}/>
          <circle cy="-130" r="22" fill={i<wickets?"#f28482":"#fff"} opacity={i<wickets?1:.18}/>
        </g>)}
      </g>}
      {scene===5 && <g>
        <ellipse cx="960" cy="580" rx="610" ry="310" fill="url(#pitch)" stroke="#9de6bb" strokeWidth="8"/>
        <path d="M960 270 V890 M350 580 H1570" stroke="#fff" strokeOpacity=".42" strokeWidth="4" strokeDasharray="12 12"/>
        <circle cx="960" cy="580" r="105" fill="none" stroke="#fff" strokeOpacity=".35" strokeWidth="4"/>
        {[0,1,2,3,4,5,6,7].map(i=><circle key={i} cx={960+Math.cos(i*Math.PI/4)*360} cy={580+Math.sin(i*Math.PI/4)*190} r="15" fill={accent}/>)}
      </g>}
      {scene===6 && <g>
        <path d="M330 800 L720 440 L1030 620 L1500 250" stroke={accent} strokeWidth="12" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
        {[ [330,800],[720,440],[1030,620],[1500,250] ].map(([x,y],i)=><circle key={i} cx={x} cy={y} r="22" fill="#fff" stroke={accent} strokeWidth="8"/>)}
      </g>}
    </svg>
    <div style={{position:"absolute",top:"6%",left:"6%",right:"6%",display:"flex",justifyContent:"space-between",alignItems:"center",fontSize:height>width?18:22,letterSpacing:4,color:accent,fontWeight:900}}>
      <span>THE CRICKET ARCHIVE</span><span>CHAPTER 0{scene+1} / 07</span>
    </div>
    <div style={{position:"absolute",left:"8%",right:"8%",top:"20%",bottom:"18%",display:"flex",flexDirection:"column",alignItems:"center",justifyContent:"center",gap:28}}>
      {scene===0 && <>{big(String(runs), "THE INNINGS THAT STARTS OUR STORY")}<div style={{fontSize:height>width?30:36,color:"#d7e6e3",fontWeight:700}}>{team} vs {opponent}</div></>}
      {scene===1 && <>{big("THE MATCH-UP", "TWO TEAMS • ONE SCORECARD")}<div style={{display:"flex",gap:50,alignItems:"center",fontSize:height>width?34:48,fontWeight:900}}><span>{team}</span><span style={{color:accent}}>VS</span><span>{opponent}</span></div><div style={{fontSize:26,color:"#b8c9ce"}}>{matchDate} • {format}</div></>}
      {scene===2 && <>{big(String(count), "RUNS ON THE SCOREBOARD")}<div style={{fontSize:28,color:"#d7e6e3"}}>A total of {runs} runs — shown as a live score build</div></>}
      {scene===3 && <>{big(rate, "RUNS PER OVER • CALCULATED FROM LEGAL BALLS")}<div style={{fontSize:height>width?28:36,color:"#d7e6e3"}}>{balls} legal balls • {overs} overs</div></>}
      {scene===4 && <>{big(`${wickets}/10`, "WICKETS LOST")}<div style={{fontSize:30,color:"#d7e6e3"}}>The cost of building the innings</div></>}
      {scene===5 && <>{big("READ THE WHOLE SCORE", "RUNS • WICKETS • OVERS • OPPOSITION")}<div style={{fontSize:height>width?25:30,color:"#d7e6e3"}}>A number only makes sense with its match context.</div></>}
      {scene===6 && <>{big(`${runs}/${wickets}`, "THE VERIFIED INNINGS RECORD")}<div style={{fontSize:height>width?28:36,color:"#d7e6e3",fontWeight:800}}>{team} vs {opponent}</div><div style={{fontSize:24,color:"#b8c9ce"}}>{title}</div></>}
    </div>
    <div style={{position:"absolute",bottom:"5%",left:"7%",right:"7%",height:7,background:"#ffffff20",borderRadius:10,overflow:"hidden"}}>
      <div style={{height:"100%",width:`${((scene+interpolate(local,[0,sceneDuration],[0,1],clamp))/7)*100}%`,background:accent,borderRadius:10}}/>
    </div>
  </AbsoluteFill>;
};
