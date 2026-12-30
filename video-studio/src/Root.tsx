import React from "react";
import { Composition } from "remotion";
import { LongIntro } from "./LongIntro";

export const Root: React.FC = () => (
  <Composition
    id="LongIntro"
    component={LongIntro}
    durationInFrames={150}
    fps={30}
    width={1920}
    height={1080}
    defaultProps={{
      title: "CRICKET STORY",
      subtitle: "THE NUMBERS BEHIND THE GAME",
    }}
  />
);
