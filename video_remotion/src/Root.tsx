import React from "react";
import { Composition } from "remotion";
import { ClinicExplainer } from "./ClinicExplainer";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="ClinicExplainer"
        component={ClinicExplainer}
        durationInFrames={720}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{
          title: "臨床衛教解說",
          scenes: [
            { id: "s1", title: "術前評估與準備", duration_sec: 8 },
            { id: "s2", title: "療程重點說明", duration_sec: 8 },
            { id: "s3", title: "術後照護與回診警訊", duration_sec: 8 },
          ],
          disclaimer: "本影片僅供衛教參考，實際診斷與治療請由醫師現場評估。",
          ctaUrl: "https://doctor-toolbox.com/",
        }}
      />
    </>
  );
};
