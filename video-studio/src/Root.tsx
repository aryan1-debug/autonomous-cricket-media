import React from "react";
import { Composition } from "remotion";
import { LongIntro } from "./LongIntro";
import { AnimatedCricketStory } from "./AnimatedCricketStory";
import { CricketStory } from "./CricketStory";

export const Root: React.FC = () => (
  <>
    <Composition
      id="LongIntro"
      component={LongIntro}
      durationInFrames={150}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={{ title: "CRICKET STORY", subtitle: "THE NUMBERS BEHIND THE GAME" }}
    />
    <Composition
      id="AnimatedShort"
      component={AnimatedCricketStory}
      durationInFrames={900}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={{ title: "INDIAN CRICKET STORY", subtitle: "HAR BALL MEIN EK NAYI STORY" }}
    />
    <Composition
      id="CricketShort"
      component={CricketStory}
      durationInFrames={5400}
      fps={60}
      width={1080}
      height={1920}
      defaultProps={{ title: "INDIAN CRICKET STORY", team: "India", opponent: "Opposition", runs: 450, wickets: 8, balls: 300, matchDate: "Historical record", format: "ODI", durationSeconds: 60 }}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, Math.ceil(Number(props.durationSeconds ?? 60) * 60)) })}
    />
    <Composition
      id="CricketStory"
      component={CricketStory}
      durationInFrames={3600}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={{ title: "CRICKET STORY", team: "India", opponent: "Opposition", runs: 450, wickets: 8, balls: 300, matchDate: "Historical record", format: "ODI", durationSeconds: 120 }}
      calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, Math.ceil(Number(props.durationSeconds ?? 120) * 30)) })}
    />
    <Composition
      id="AnimatedLong"
      component={AnimatedCricketStory}
      durationInFrames={3600}
      fps={30}
      width={1920}
      height={1080}
      defaultProps={{ title: "CRICKET KI KAHANI", subtitle: "NUMBERS • DRAMA • CRICKET" }}
    />
  </>
);
