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
          title: "高位深層筋膜拉皮原理圖解",
          scenes: [
            {
              id: "s1",
              blueprint: "deep_plane_facelift",
              title: "深層筋膜解離與骨膜錨定",
              caption: "於深層筋膜下精確解離維持韌帶，將筋膜與軟組織立體向上後方復位並錨定於骨膜，減少表皮拉扯。",
              labels: [
                { text: "深層筋膜復位", tone: "neutral" },
                { text: "表皮低張力縫合", tone: "optimal" },
              ],
              duration_sec: 8,
            },
            {
              id: "s2",
              blueprint: "contrast",
              title: "傳統拉皮與深層提拉對比",
              caption: "傳統方式表皮承受張力較大；深層提拉將支撐力固定於骨膜，大幅減輕疤痕與耳垂牽拉風險。",
              labels: [
                { text: "避免表皮過度拉扯", tone: "warning" },
                { text: "深層骨架支撐", tone: "optimal" },
              ],
              duration_sec: 8,
            },
            {
              id: "s3",
              blueprint: "timeline",
              title: "術後恢復與追蹤階段",
              caption: "術後初期局部腫脹與暫時麻木會隨時間逐步改善，恢復程度因人而異，請定期回診由醫師評估。",
              labels: [
                { text: "初期溫和照護", tone: "neutral" },
                { text: "異常警訊即回診", tone: "warning" },
              ],
              duration_sec: 8,
            },
          ],
          disclaimer: "一般醫學知識說明，非個人化診斷；實際狀況須由醫師當面評估",
          ctaUrl: "https://doctor-toolbox.com/",
        }}
      />
    </>
  );
};
