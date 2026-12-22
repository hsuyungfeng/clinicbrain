import React from "react";
import {
  AbsoluteFill,
  Easing,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export interface SceneLabel {
  text: string;
  tone?: "neutral" | "warning" | "optimal";
}

export interface SceneItem {
  id?: string;
  blueprint?: string;
  title: string;
  caption?: string;
  subtitle?: string;
  labels?: Array<string | SceneLabel>;
  duration_sec?: number;
}

export interface ClinicExplainerProps {
  title: string;
  scenes: SceneItem[];
  disclaimer?: string;
  ctaUrl?: string;
}

const TONE_STYLE: Record<string, { bg: string; border: string; text: string }> = {
  warning: { bg: "rgba(245, 158, 11, 0.16)", border: "rgba(245, 158, 11, 0.55)", text: "#fcd34d" },
  optimal: { bg: "rgba(16, 185, 129, 0.16)", border: "rgba(16, 185, 129, 0.55)", text: "#6ee7b7" },
  neutral: { bg: "rgba(56, 189, 248, 0.15)", border: "rgba(56, 189, 248, 0.5)", text: "#7dd3fc" },
};

const SceneVectorVisual: React.FC<{ blueprint: string; sceneIndex: number }> = ({
  blueprint,
  sceneIndex,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pulse = 0.65 + 0.35 * Math.sin((frame / fps) * Math.PI * 1.5);
  const travel = interpolate(frame % (fps * 3), [0, fps * 3], [0, 1], {
    extrapolateRight: "clamp",
  });

  if (blueprint === "contrast" || sceneIndex === 1) {
    const leftIn = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
    const rightIn = spring({ frame: Math.max(0, frame - 8), fps, config: { damping: 16, stiffness: 120 } });
    return (
      <div style={{ display: "flex", gap: 28, width: "100%", height: 220 }}>
        <div
          style={{
            flex: 1,
            borderRadius: 20,
            padding: 28,
            background: "linear-gradient(135deg, rgba(245,158,11,0.16), rgba(30,41,59,0.85))",
            border: "1.5px solid rgba(245,158,11,0.45)",
            transform: `translateY(${(1 - leftIn) * 28}px)`,
            opacity: leftIn,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
          }}
        >
          <div style={{ fontSize: 24, fontWeight: 700, color: "#fbbf24", marginBottom: 10 }}>
            ⚠️ 傳統／常見誤區
          </div>
          <div style={{ fontSize: 20, color: "#cbd5e1", lineHeight: 1.5 }}>
            組織張力較高或處置方式不當，容易延長修復負擔
          </div>
        </div>
        <div
          style={{
            flex: 1,
            borderRadius: 20,
            padding: 28,
            background: "linear-gradient(135deg, rgba(16,185,129,0.18), rgba(15,23,42,0.9))",
            border: "1.5px solid rgba(16,185,129,0.55)",
            transform: `translateY(${(1 - rightIn) * 28}px)`,
            opacity: rightIn,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
          }}
        >
          <div style={{ fontSize: 24, fontWeight: 700, color: "#34d399", marginBottom: 10 }}>
            ✅ 建議臨床照護
          </div>
          <div style={{ fontSize: 20, color: "#e2e8f0", lineHeight: 1.5 }}>
            精準保護深層結構與黏膜屏障，降低不適並穩定恢復
          </div>
        </div>
      </div>
    );
  }

  if (blueprint === "timeline" || blueprint === "care_redflag" || sceneIndex === 2) {
    const progressLine = interpolate(frame, [0, fps * 2.2], [0, 760], {
      easing: Easing.out(Easing.cubic),
      extrapolateRight: "clamp",
    });
    const nodes = [
      { x: 140, label: "初期穩定", sub: "溫和照護" },
      { x: 520, label: "組織修復", sub: "逐步緩解" },
      { x: 900, label: "追蹤評估", sub: "警訊即回診" },
    ];
    return (
      <svg width="1040" height="210" viewBox="0 0 1040 210" style={{ width: "100%", height: 210 }}>
        <line x1="140" y1="88" x2="900" y2="88" stroke="rgba(148,163,184,0.28)" strokeWidth="6" strokeLinecap="round" />
        <line x1="140" y1="88" x2={140 + progressLine} y2="88" stroke="#38bdf8" strokeWidth="6" strokeLinecap="round" />
        {nodes.map((n, i) => {
          const appear = spring({ frame: Math.max(0, frame - i * 10), fps, config: { damping: 14 } });
          return (
            <g key={n.label} opacity={appear}>
              <circle cx={n.x} cy="88" r={24 + (i === 2 ? 4 * pulse : 0)} fill="rgba(56,189,248,0.18)" />
              <circle cx={n.x} cy="88" r="14" fill={i === 2 ? "#34d399" : "#38bdf8"} />
              <text x={n.x} y="142" textAnchor="middle" fill="#f8fafc" fontSize="24" fontWeight="700">
                {n.label}
              </text>
              <text x={n.x} y="174" textAnchor="middle" fill="#94a3b8" fontSize="19">
                {n.sub}
              </text>
            </g>
          );
        })}
      </svg>
    );
  }

  // Default: animated 3-node medical mechanism flow
  const dotX = 180 + travel * 680;
  const steps = [
    { x: 180, title: "01 機轉起點", color: "#38bdf8" },
    { x: 520, title: "02 核心處置", color: "#818cf8" },
    { x: 860, title: "03 屏障修復", color: "#34d399" },
  ];
  return (
    <svg width="1040" height="210" viewBox="0 0 1040 210" style={{ width: "100%", height: 210 }}>
      <defs>
        <linearGradient id="flowGrad" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%" stopColor="#38bdf8" />
          <stop offset="50%" stopColor="#818cf8" />
          <stop offset="100%" stopColor="#34d399" />
        </linearGradient>
      </defs>
      <line x1="180" y1="92" x2="860" y2="92" stroke="url(#flowGrad)" strokeWidth="5" strokeDasharray="12 8" opacity="0.65" />
      <circle cx={dotX} cy="92" r="11" fill="#e0f2fe" opacity={pulse} />
      {steps.map((st, i) => {
        const s = spring({ frame: Math.max(0, frame - i * 8), fps, config: { damping: 14 } });
        return (
          <g key={st.title} transform={`translate(${st.x}, 92) scale(${s})`}>
            <rect x="-112" y="-42" width="224" height="84" rx="18" fill="rgba(15,23,42,0.92)" stroke={st.color} strokeWidth="2.5" />
            <text x="0" y="8" textAnchor="middle" fill="#f8fafc" fontSize="22" fontWeight="700">
              {st.title}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

const SceneCard: React.FC<{ scene: SceneItem; index: number; total: number; durFrames: number }> = ({
  scene,
  index,
  total,
  durFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({ frame, fps, config: { damping: 18, stiffness: 110 } });
  const exit = interpolate(frame, [Math.max(0, durFrames - 12), durFrames], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity = Math.min(enter, exit);
  const translateY = (1 - enter) * 28;

  const captionText = scene.caption || scene.subtitle || "";
  const normLabels: SceneLabel[] = (scene.labels || []).slice(0, 4).map((lb) =>
    typeof lb === "string" ? { text: lb, tone: "neutral" } : lb
  );

  return (
    <div
      style={{
        position: "absolute",
        top: 170,
        left: 72,
        right: 72,
        bottom: 120,
        opacity,
        transform: `translateY(${translateY}px)`,
        borderRadius: 28,
        padding: "40px 48px",
        background: "linear-gradient(160deg, rgba(30,41,59,0.88), rgba(15,23,42,0.94))",
        border: "1.5px solid rgba(148,163,184,0.22)",
        boxShadow: "0 24px 60px rgba(2,6,23,0.55)",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
      }}
    >
      <div>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 20 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
            <span
              style={{
                padding: "6px 16px",
                borderRadius: 999,
                fontSize: 20,
                fontWeight: 700,
                backgroundColor: "rgba(56,189,248,0.18)",
                color: "#38bdf8",
                border: "1px solid rgba(56,189,248,0.4)",
              }}
            >
              幕 {index + 1} / {total}
            </span>
            <div style={{ fontSize: 42, fontWeight: 800, color: "#f8fafc", letterSpacing: 0.5 }}>
              {scene.title}
            </div>
          </div>
        </div>

        <div style={{ marginTop: 12, marginBottom: 20 }}>
          <SceneVectorVisual blueprint={scene.blueprint || "process_diagram"} sceneIndex={index} />
        </div>

        {normLabels.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginBottom: 22 }}>
            {normLabels.map((lb, idx) => {
              const st = TONE_STYLE[lb.tone || "neutral"] || TONE_STYLE.neutral;
              const pillIn = spring({
                frame: Math.max(0, frame - 8 - idx * 5),
                fps,
                config: { damping: 16 },
              });
              return (
                <span
                  key={`${lb.text}-${idx}`}
                  style={{
                    padding: "8px 20px",
                    borderRadius: 999,
                    fontSize: 22,
                    fontWeight: 600,
                    backgroundColor: st.bg,
                    border: `1.5px solid ${st.border}`,
                    color: st.text,
                    opacity: pillIn,
                    transform: `scale(${0.92 + 0.08 * pillIn})`,
                  }}
                >
                  {lb.text}
                </span>
              );
            })}
          </div>
        )}
      </div>

      {/* 字幕安全區 */}
      {captionText && (
        <div
          style={{
            padding: "24px 30px",
            borderRadius: 20,
            backgroundColor: "rgba(2, 6, 23, 0.62)",
            borderLeft: "5px solid #38bdf8",
            fontSize: 30,
            lineHeight: 1.6,
            color: "#f1f5f9",
            fontWeight: 500,
          }}
        >
          {captionText}
        </div>
      )}
    </div>
  );
};

export const ClinicExplainer: React.FC<ClinicExplainerProps> = ({
  title,
  scenes,
  disclaimer = "一般醫學知識說明，非個人化診斷；實際狀況須由醫師當面評估",
  ctaUrl = "https://doctor-toolbox.com/",
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const totalProgress = interpolate(frame, [0, Math.max(1, durationInFrames - 1)], [0, 100], {
    extrapolateRight: "clamp",
  });

  let offset = 0;

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 18% 15%, #172554 0%, #0f172a 48%, #020617 100%)",
        color: "#f8fafc",
        fontFamily: "'Noto Sans TC', 'PingFang TC', 'Microsoft JhengHei', sans-serif",
      }}
    >
      {/* 頂部標題與進度條 */}
      <div
        style={{
          position: "absolute",
          top: 44,
          left: 72,
          right: 72,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <span
            style={{
              padding: "8px 18px",
              borderRadius: 12,
              backgroundColor: "rgba(56, 189, 248, 0.16)",
              border: "1px solid rgba(56, 189, 248, 0.4)",
              color: "#7dd3fc",
              fontSize: 22,
              fontWeight: 700,
            }}
          >
            臨床衛教解說
          </span>
          <div style={{ fontSize: 44, fontWeight: 800, color: "#f8fafc" }}>{title}</div>
        </div>
      </div>

      {/* 全片細緻進度條 */}
      <div
        style={{
          position: "absolute",
          top: 132,
          left: 72,
          right: 72,
          height: 6,
          borderRadius: 999,
          backgroundColor: "rgba(148,163,184,0.2)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            width: `${totalProgress}%`,
            height: "100%",
            background: "linear-gradient(90deg, #38bdf8, #818cf8, #34d399)",
          }}
        />
      </div>

      {/* 各幕內容 */}
      {scenes.map((scene, index) => {
        const durFrames = Math.max(30, Math.round((scene.duration_sec || 8) * fps));
        const from = offset;
        offset += durFrames;
        return (
          <Sequence key={scene.id || `scene-${index}`} from={from} durationInFrames={durFrames}>
            <SceneCard scene={scene} index={index} total={scenes.length} durFrames={durFrames} />
          </Sequence>
        );
      })}

      {/* 固定合規免責聲明與 CTA 頁尾 */}
      <div
        style={{
          position: "absolute",
          bottom: 34,
          left: 72,
          right: 72,
          paddingTop: 18,
          borderTop: "1px solid rgba(148,163,184,0.22)",
          fontSize: 22,
          color: "#94a3b8",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <span>{disclaimer}</span>
        <span style={{ color: "#38bdf8", fontWeight: 700 }}>{ctaUrl}</span>
      </div>
    </AbsoluteFill>
  );
};
