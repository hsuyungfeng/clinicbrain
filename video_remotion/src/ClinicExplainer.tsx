import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame, useVideoConfig } from "remotion";

export interface SceneItem {
  id: string;
  title: string;
  subtitle?: string;
  duration_sec?: number;
}

export interface ClinicExplainerProps {
  title: string;
  scenes: SceneItem[];
  disclaimer?: string;
  ctaUrl?: string;
}

export const ClinicExplainer: React.FC<ClinicExplainerProps> = ({
  title,
  scenes,
  disclaimer = "本影片僅供衛教參考，實際診斷與治療請由醫師現場評估。",
  ctaUrl = "https://doctor-toolbox.com/",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  let offset = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0f172a", color: "#f8fafc", fontFamily: "Noto Sans TC, sans-serif", padding: 48 }}>
      <div style={{ fontSize: 40, fontWeight: 700, marginBottom: 24 }}>{title}</div>
      {scenes.map((scene) => {
        const durFrames = Math.max(30, Math.round((scene.duration_sec || 6) * fps));
        const from = offset;
        offset += durFrames;
        return (
          <Sequence key={scene.id} from={from} durationInFrames={durFrames}>
            <div style={{ marginTop: 96, padding: 32, borderRadius: 20, backgroundColor: "#1e293b" }}>
              <div style={{ fontSize: 34, fontWeight: 700, color: "#38bdf8" }}>{scene.title}</div>
              {scene.subtitle && <div style={{ fontSize: 26, marginTop: 16, color: "#e2e8f0" }}>{scene.subtitle}</div>}
            </div>
          </Sequence>
        );
      })}
      <div style={{ position: "absolute", bottom: 36, left: 48, right: 48, fontSize: 20, color: "#94a3b8", display: "flex", justifyContent: "space-between" }}>
        <span>{disclaimer}</span>
        <span style={{ color: "#38bdf8" }}>{ctaUrl}</span>
      </div>
    </AbsoluteFill>
  );
};
