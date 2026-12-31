import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

type Props = { title?: string; subtitle?: string; };
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };

export const AnimatedCricketStory: React.FC<Props> = ({
  title = "GULLY CRICKET KI KAHANI",
  subtitle = "HAR BALL MEIN EK NAYI STORY",
}) => {
  const f = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = f / fps;
  const portrait = height > width;
  const ballX = interpolate(f % (fps * 8), [0, fps * 1.2, fps * 2.8, fps * 4.4, fps * 7.9], [width * .78, width * .58, width * .34, width * .12, width * .78], clamp);
  const ballY = interpolate(f % (fps * 8), [0, fps * 1.2, fps * 2.8, fps * 4.4, fps * 7.9], [height * .59, height * .38, height * .23, height * .44, height * .59], clamp);
  const swing = Math.sin((f / fps) * Math.PI * 2.1) * 17;
  const run = Math.sin((f / fps) * Math.PI * 3.2) * 22;
  const camera = Math.sin(t * .55) * (portrait ? 7 : 13);
  const scene = Math.floor(t / 4) % 4;
  const titleIn = interpolate(f, [0, fps * .6, fps * 1.5], [0, 1, 1], clamp);
  const titleOut = interpolate(f, [fps * 3.1, fps * 4.0], [1, 0], clamp);
  const showTitle = titleIn * titleOut;
  const scale = portrait ? 1 : .82;
  const groundY = portrait ? 1190 : 760;
  return (
    <AbsoluteFill style={{ background: "linear-gradient(180deg,#79c9ef 0%,#d9f0d5 53%,#3d9b58 54%,#17633d 100%)", overflow: "hidden", fontFamily: "Arial, 'Noto Sans Devanagari', sans-serif" }}>
      <svg viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice" style={{ position: "absolute", width: "100%", height: "100%", transform: `scale(1.06) translateX(${camera}px)` }}>
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#55b7e9"/><stop offset="1" stopColor="#d5f0d8"/></linearGradient>
          <linearGradient id="grass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#59b65d"/><stop offset="1" stopColor="#17633c"/></linearGradient>
          <filter id="shadow"><feGaussianBlur stdDeviation="12"/></filter>
        </defs>
        <rect width="1920" height="1080" fill="url(#sky)"/>
        <circle cx="1570" cy="145" r="76" fill="#fff1a8"/>
        {Array.from({length:7}).map((_,i)=><g key={i} transform={`translate(${i*300-35},0)`}><rect x="0" y="365" width="245" height="285" rx="8" fill={["#e8a56d","#f0d18b","#df8f78"][i%3]}/><path d="M-15 365 L120 245 L260 365Z" fill={["#b94f43","#7e5147","#d16b49"][i%3]}/><rect x="95" y="450" width="56" height="88" fill="#5c4038"/><rect x="22" y="415" width="54" height="48" fill="#a7d8e8"/><rect x="170" y="415" width="48" height="48" fill="#a7d8e8"/></g>)}
        <path d="M0 640 Q480 580 960 650 T1920 620 V1080 H0Z" fill="url(#grass)"/>
        <ellipse cx="960" cy="800" rx="640" ry="260" fill="#3b9a55" stroke="#b9e8a0" strokeWidth="8"/>
        <path d="M760 570 Q960 520 1160 570 L1100 910 Q960 950 820 910Z" fill="#caa477" stroke="#f0d4a7" strokeWidth="7"/>
        <path d="M900 610 V880 M1020 610 V880" stroke="#f4e4c4" strokeWidth="8" strokeDasharray="18 14"/>
        {Array.from({length:55}).map((_,i)=><circle key={i} cx={(i*137)%1920} cy={600+(i*31)%180} r={5+(i%4)*2} fill={["#f9e7c3","#f2b8a4","#fff"][i%3]} opacity=".85"/>)}
        <ellipse cx="960" cy="940" rx="350" ry="42" fill="#082c20" opacity=".25" filter="url(#shadow)"/>
        {/* Original cartoon batter */}
        <g transform={`translate(930 0) rotate(${scene===0?swing:scene===1?-18:scene===2?28:0} 0 710)`}>
          <circle cx="0" cy="525" r="66" fill="#9a5938" stroke="#542f28" strokeWidth="9"/>
          <path d="M-62 505 Q-38 420 45 458 L66 506Z" fill="#242b35"/><path d="M-67 526 Q0 545 65 526" stroke="#f1c59a" strokeWidth="9" fill="none"/>
          <path d="M-75 605 Q0 565 78 605 L105 790 L-110 790Z" fill={scene===2?"#e6a83c":"#2463a6"} stroke="#17385b" strokeWidth="12"/>
          <path d="M-58 625 L-170 715 L-105 760 L-5 680 M60 625 L145 690 L112 735 L10 680" stroke="#9a5938" strokeWidth="34" strokeLinecap="round" fill="none"/>
          <path d="M-50 780 L-95 925 L-145 985 M55 780 L90 925 L150 985" stroke="#e6d7c7" strokeWidth="42" strokeLinecap="round" fill="none"/>
          <path d="M-180 715 L-270 500" stroke="#c79554" strokeWidth="26" strokeLinecap="round"/>
          <path d="M-270 500 L-286 470" stroke="#f2d8a7" strokeWidth="36" strokeLinecap="round"/>
          <path d="M-145 985 L-210 1000 M150 985 L220 1000" stroke="#292d39" strokeWidth="36" strokeLinecap="round"/>
        </g>
        {/* Bowler and wicket keeper */}
        <g transform={`translate(${scene===1?460+run:470} 0)`}>
          <circle cx="0" cy="590" r="47" fill="#a96a47" stroke="#633d2d" strokeWidth="7"/>
          <path d="M-46 580 Q-20 515 42 555 L46 585Z" fill="#252b32"/>
          <path d="M-54 645 L55 645 L85 795 L-80 795Z" fill="#d84e43" stroke="#8c342f" strokeWidth="9"/>
          <path d="M-30 650 L-100 535 L-75 505 M35 650 L105 560 L135 520" stroke="#a96a47" strokeWidth="27" strokeLinecap="round" fill="none"/>
          <path d="M-42 790 L-70 930 M42 790 L78 930" stroke="#f0e6d5" strokeWidth="34" strokeLinecap="round"/>
        </g>
        <g transform="translate(1430 0)">
          <circle cx="0" cy="650" r="43" fill="#8d5238" stroke="#573526" strokeWidth="7"/>
          <path d="M-45 642 Q0 570 45 642Z" fill="#20252b"/>
          <path d="M-52 700 L50 700 L72 820 L-72 820Z" fill="#f0c34e" stroke="#9e7d2e" strokeWidth="8"/>
          <path d="M-28 815 L-55 935 M28 815 L55 935" stroke="#f2e9d8" strokeWidth="30" strokeLinecap="round"/>
        </g>
        {/* Stumps */}
        {[0,1,2].map(i=><rect key={i} x={1110+i*22} y="730" width="10" height="118" rx="4" fill="#f6e8c9"/>)}
        {/* Ball flight */}
        <circle cx={ballX/width*1920} cy={ballY/height*1080} r="36" fill="#d9483f" stroke="#fff0e5" strokeWidth="7"/>
        <path d={`M ${ballX/width*1920-12} ${ballY/height*1080-28} Q ${ballX/width*1920+20} ${ballY/height*1080} ${ballX/width*1920-12} ${ballY/height*1080+28}`} stroke="#fff" strokeWidth="4" fill="none"/>
        <path d={`M ${ballX/width*1920-100} ${ballY/height*1080+35} Q ${ballX/width*1920-45} ${ballY/height*1080+70} ${ballX/width*1920-5} ${ballY/height*1080+45}`} stroke="#fff" strokeOpacity=".55" strokeWidth="10" fill="none"/>
      </svg>
      <div style={{ position:"absolute", top: portrait?"7%":"6%", left:"6%", right:"6%", padding:"18px 26px", borderRadius:22, background:"rgba(12,35,29,.76)", border:"2px solid rgba(255,255,255,.25)", color:"#fff", textAlign:"center", fontSize:portrait?36:28, fontWeight:900, letterSpacing:2, opacity:showTitle, transform:`translateY(${(1-showTitle)*-24}px)`, textShadow:"0 4px 16px #000" }}>{title}</div>
      <div style={{ position:"absolute", bottom:portrait?"8%":"6%", left:"7%", right:"7%", textAlign:"center", color:"#fff4d6", fontSize:portrait?25:23, fontWeight:800, letterSpacing:2, textShadow:"0 3px 10px #123", opacity:interpolate(f,[fps*1,fps*2],[0,1],clamp) }}>{subtitle}</div>
      <div style={{ position:"absolute", bottom:portrait?"3%":"2.5%", right:"5%", color:"#fff", fontSize:portrait?17:14, fontWeight:700, opacity:.8 }}>CRICKET • STORIES • INDIA</div>
    </AbsoluteFill>
  );
};
