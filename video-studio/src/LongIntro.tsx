import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

type Props = { title?: string; subtitle?: string };
export const LongIntro: React.FC<Props> = ({ title = "CRICKET STORY", subtitle = "THE NUMBERS BEHIND THE GAME" }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const reveal = spring({ frame, fps, config: { damping: 16, stiffness: 90, mass: 0.8 } });
  const ballX = interpolate(frame, [0, 38, 72, 149], [-260, 580, 1120, 2180], { extrapolateRight: "clamp" });
  const ballY = interpolate(frame, [0, 38, 72, 149], [850, 300, 650, 220], { extrapolateRight: "clamp" });
  const fade = interpolate(frame, [0, 12, 130, 150], [0, 1, 1, 0], { extrapolateRight: "clamp" });
  const titleY = interpolate(reveal, [0, 1], [90, 0]);
  return (
    <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 45%, #174b48 0%, #071522 55%, #030912 100%)", color: "white", fontFamily: "Arial, sans-serif", overflow: "hidden" }}>
      <svg width="1920" height="1080" viewBox="0 0 1920 1080" style={{ position: "absolute", inset: 0 }}>
        <defs><linearGradient id="pitch" x1="0" x2="1"><stop offset="0" stopColor="#14513f"/><stop offset="1" stopColor="#2e8b62"/></linearGradient><filter id="glow"><feGaussianBlur stdDeviation="22"/></filter></defs>
        <ellipse cx="960" cy="850" rx="760" ry="250" fill="url(#pitch)" opacity=".42"/>
        {Array.from({ length: 12 }).map((_, i) => <path key={i} d={`M ${180+i*140} 900 Q 960 ${260+i*32} ${1740-i*100} 900`} stroke="#8de4b6" strokeOpacity=".13" strokeWidth="3" fill="none"/>)}
        <circle cx={ballX} cy={ballY} r="94" fill="#f15a48" opacity=".18" filter="url(#glow)"/>
        <circle cx={ballX} cy={ballY} r="38" fill="#f15a48" stroke="#ffd1c7" strokeWidth="5"/>
        <path d={`M ${ballX-20} ${ballY-31} Q ${ballX+14} ${ballY} ${ballX-20} ${ballY+31}`} stroke="white" strokeWidth="3" fill="none" opacity=".8"/>
      </svg>
      <div style={{ position: "absolute", left: 150, top: 120, color: "#65e4b1", fontSize: 25, letterSpacing: 9, fontWeight: 800, opacity: fade }}>THE CRICKET ARCHIVE</div>
      <div style={{ position: "absolute", left: 150, top: 380, width: 1500, opacity: fade, transform: `translateY(${titleY}px)` }}>
        <div style={{ fontSize: 112, fontWeight: 900, lineHeight: 1.03, letterSpacing: -3, textShadow: "0 12px 40px #0009" }}>{title}</div>
        <div style={{ marginTop: 34, fontSize: 34, color: "#b8d7d2", letterSpacing: 5, fontWeight: 600 }}>{subtitle}</div>
        <div style={{ marginTop: 54, width: 260, height: 8, borderRadius: 8, background: "#58e0aa", transform: `scaleX(${reveal})`, transformOrigin: "left" }}/>
      </div>
      <div style={{ position: "absolute", bottom: 90, right: 150, fontSize: 20, letterSpacing: 5, color: "#7d9e9e", opacity: fade }}>DATA • DRAMA • CRICKET</div>
    </AbsoluteFill>
  );
};
