import React from "react";
import { Composition } from "remotion";
import { LongIntro } from "./LongIntro";
import { AnimatedCricketStory } from "./AnimatedCricketStory";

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
