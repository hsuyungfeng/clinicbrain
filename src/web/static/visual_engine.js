(function (root) {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  // 固定調色盤常數（代號至色碼對照表，鍵集合與 Python PALETTE_TOKENS 完全一致）
  const PALETTE = Object.freeze({
    fat: "#f6b93b",
    oil: "#fde9a8",
    blood: "#e25555",
    skin: "#f7d9c4",
    neutral: "#64748b",
    accent: "#2b6cb0",
    warn: "#d9534f",
    ok: "#2f9e6b",
    gel: "#6ee7b7",
    pale: "#f1f5f9"
  });

  function cloneObject(obj) {
    if (obj === null || typeof obj !== "object") return obj;
    return JSON.parse(JSON.stringify(obj));
  }

  function clampNumber(val, min, max) {
    const num = Number(val);
    if (!Number.isFinite(num)) return min;
    return Math.max(min, Math.min(max, num));
  }

  // 確定性雜湊函式（以索引與種子推導數值，純數學計算無亂數）
  function deterministicHash(seed, idx) {
    const s = Number(seed) || 1;
    const i = Number(idx) || 0;
    const v = Math.sin(s * 12.9898 + i * 78.233) * 43758.5453;
    return v - Math.floor(v);
  }

  // ClinicMotion 物理動態數學庫（純數學、零外部依賴、100% 確定性）
  const ClinicMotion = Object.freeze({
    bezier: function (x1, y1, x2, y2, t) {
      t = clampNumber(t, 0, 1);
      if (x1 === y1 && x2 === y2) return t;
      let s = t;
      for (let i = 0; i < 5; i++) {
        const slope = 3 * (1 - 3 * x2 + 3 * x1) * s * s + 2 * (3 * x2 - 6 * x1) * s + 3 * x1;
        if (Math.abs(slope) < 1e-5) break;
        const curX = (1 - 3 * x2 + 3 * x1) * s * s * s + (3 * x2 - 6 * x1) * s * s + (3 * x1) * s - t;
        s -= curX / slope;
      }
      s = clampNumber(s, 0, 1);
      return (1 - 3 * y2 + 3 * y1) * s * s * s + (3 * y2 - 6 * y1) * s * s + (3 * y1) * s;
    },
    easeOutCubic: function (t) {
      t = clampNumber(t, 0, 1);
      const inv = 1 - t;
      return 1 - inv * inv * inv;
    },
    easeInOutQuad: function (t) {
      t = clampNumber(t, 0, 1);
      return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    },
    easeOutExpo: function (t) {
      t = clampNumber(t, 0, 1);
      return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
    },
    easeInOutCubic: function (t) {
      t = clampNumber(t, 0, 1);
      return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    },
    subtitleSafeY: function (canvasHeight, lineCount) {
      const h = Number(canvasHeight) || 434;
      const lines = Math.max(1, Number(lineCount) || 1);
      return Math.max(Math.round(h * 0.72), h - 28 - lines * 22);
    },
    springGentle: function (t) {
      t = clampNumber(t, 0, 1);
      if (t === 0) return 0;
      if (t === 1) return 1;
      const c4 = (2 * Math.PI) / 3;
      return Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * c4) + 1;
    },
    anticipate: function (t) {
      t = clampNumber(t, 0, 1);
      const tension = 1.70158;
      return t * t * ((tension + 1) * t - tension);
    },
    breathing: function (u, freq, amp) {
      const f = freq || 2.0;
      const a = amp !== undefined ? amp : 0.015;
      return 1.0 + Math.sin(u * Math.PI * 2 * f) * a;
    },
    ripple: function (u, phaseOffset, maxRadius) {
      const p = ((u * 2.5 + (phaseOffset || 0)) % 1.0);
      const r = p * (maxRadius || 36);
      const alpha = Math.sin(p * Math.PI) * 0.75;
      return { radius: r, opacity: clampNumber(alpha, 0, 1) };
    },
    brownian: function (seed, idx, u, scale) {
      const s = scale || 4;
      const h1 = deterministicHash(seed, idx * 3 + 1);
      const h2 = deterministicHash(seed, idx * 3 + 2);
      const dx = Math.sin(u * Math.PI * 4 + h1 * Math.PI * 2) * s;
      const dy = Math.cos(u * Math.PI * 4 + h2 * Math.PI * 2) * s;
      return { dx: dx, dy: dy };
    }
  });

  function createCtx(parentGroup) {
    function makeElement(name, attrs, parent) {
      const el = document.createElementNS(SVG_NS, name);
      if (attrs) {
        for (const k of Object.keys(attrs)) {
          const val = attrs[k];
          if (val !== undefined && val !== null) {
            el.setAttribute(k, String(val));
          }
        }
      }
      const targetParent = parent || parentGroup;
      if (targetParent) {
        targetParent.appendChild(el);
      }
      return el;
    }

    return {
      svg: parentGroup,
      rect: function (attrs, parent) {
        // 主場景背景（data-bg）改用柔和漸層；其餘矩形維持原填色
        if (attrs && attrs["data-bg"] === "1" && attrs.fill === "#0f172a") {
          attrs = Object.assign({}, attrs, { fill: "url(#grad-canvas-bg)" });
        }
        return makeElement("rect", attrs, parent);
      },
      circle: function (attrs, parent) {
        return makeElement("circle", attrs, parent);
      },
      line: function (attrs, parent) {
        return makeElement("line", attrs, parent);
      },
      path: function (attrs, parent) {
        return makeElement("path", attrs, parent);
      },
      polygon: function (attrs, parent) {
        return makeElement("polygon", attrs, parent);
      },
      ellipse: function (attrs, parent) {
        return makeElement("ellipse", attrs, parent);
      },
      group: function (attrs, parent) {
        return makeElement("g", attrs, parent);
      },
      text: function (attrs, textString, parent) {
        const el = makeElement("text", attrs, parent);
        el.textContent = textString != null ? String(textString) : "";
        return el;
      },
      palette: function (token, fallback) {
        return PALETTE[token] || fallback || PALETTE.neutral;
      },
      clamp: clampNumber,
      hash: deterministicHash,
      motion: ClinicMotion
    };
  }

  // 精緻醫療插畫風 2.5：以純 DOM API 注入共用漸層與柔和陰影定義（零被禁 API）
  function ensureVisualDefs(svgEl) {
    if (!svgEl || svgEl.querySelector("#soft-shadow")) return;
    const defs = document.createElementNS(SVG_NS, "defs");

    function addLinearGradient(id, x1, y1, x2, y2, stops) {
      const lg = document.createElementNS(SVG_NS, "linearGradient");
      lg.setAttribute("id", id);
      lg.setAttribute("x1", x1);
      lg.setAttribute("y1", y1);
      lg.setAttribute("x2", x2);
      lg.setAttribute("y2", y2);
      for (let i = 0; i < stops.length; i++) {
        const st = document.createElementNS(SVG_NS, "stop");
        st.setAttribute("offset", stops[i].offset);
        st.setAttribute("stop-color", stops[i].color);
        if (stops[i].opacity !== undefined) {
          st.setAttribute("stop-opacity", String(stops[i].opacity));
        }
        lg.appendChild(st);
      }
      defs.appendChild(lg);
    }

    addLinearGradient("grad-canvas-bg", "0%", "0%", "0%", "100%", [
      { offset: "0%", color: "#0b1528" },
      { offset: "55%", color: "#0f172a" },
      { offset: "100%", color: "#132038" }
    ]);
    addLinearGradient("grad-pill-active", "0%", "0%", "100%", "100%", [
      { offset: "0%", color: "#1e40af", opacity: 0.92 },
      { offset: "100%", color: "#1e3a5f", opacity: 0.96 }
    ]);
    addLinearGradient("grad-pill-passed", "0%", "0%", "100%", "100%", [
      { offset: "0%", color: "#172554", opacity: 0.85 },
      { offset: "100%", color: "#162032", opacity: 0.9 }
    ]);
    addLinearGradient("grad-pill-idle", "0%", "0%", "0%", "100%", [
      { offset: "0%", color: "#0f172a", opacity: 0.8 },
      { offset: "100%", color: "#090f1d", opacity: 0.85 }
    ]);

    function addRadialGradient(id, cx, cy, r, stops) {
      const rg = document.createElementNS(SVG_NS, "radialGradient");
      rg.setAttribute("id", id);
      rg.setAttribute("cx", cx);
      rg.setAttribute("cy", cy);
      rg.setAttribute("r", r);
      for (let i = 0; i < stops.length; i++) {
        const st = document.createElementNS(SVG_NS, "stop");
        st.setAttribute("offset", stops[i].offset);
        st.setAttribute("stop-color", stops[i].color);
        if (stops[i].opacity !== undefined) {
          st.setAttribute("stop-opacity", String(stops[i].opacity));
        }
        rg.appendChild(st);
      }
      defs.appendChild(rg);
    }

    addRadialGradient("grad-tissue-subsurface", "40%", "40%", "65%", [
      { offset: "0%", color: "#fde9a8", opacity: 0.95 },
      { offset: "60%", color: "#f6b93b", opacity: 0.9 },
      { offset: "100%", color: "#d97706", opacity: 0.85 }
    ]);
    addRadialGradient("grad-energy-core", "50%", "50%", "50%", [
      { offset: "0%", color: "#ffffff", opacity: 1 },
      { offset: "35%", color: "#38bdf8", opacity: 0.85 },
      { offset: "100%", color: "#0284c7", opacity: 0 }
    ]);
    addRadialGradient("grad-healing-glow", "50%", "50%", "50%", [
      { offset: "0%", color: "#fef08a", opacity: 0.85 },
      { offset: "65%", color: "#eab308", opacity: 0.4 },
      { offset: "100%", color: "#ca8a04", opacity: 0 }
    ]);
    addRadialGradient("grad-mucosa-inflamed", "45%", "45%", "55%", [
      { offset: "0%", color: "#fca5a5", opacity: 0.95 },
      { offset: "65%", color: "#ef4444", opacity: 0.85 },
      { offset: "100%", color: "#991b1b", opacity: 0.9 }
    ]);
    addLinearGradient("grad-fascia-sheen", "0%", "0%", "100%", "100%", [
      { offset: "0%", color: "#e2e8f0" },
      { offset: "50%", color: "#ffffff" },
      { offset: "100%", color: "#94a3b8" }
    ]);
    addLinearGradient("grad-fascia-highlight", "0%", "0%", "100%", "0%", [
      { offset: "0%", color: "#f59e0b", opacity: 0.1 },
      { offset: "50%", color: "#ffffff", opacity: 0.8 },
      { offset: "100%", color: "#f59e0b", opacity: 0.1 }
    ]);
    addLinearGradient("grad-energy-beam", "0%", "0%", "0%", "100%", [
      { offset: "0%", color: "#38bdf8", opacity: 0.85 },
      { offset: "65%", color: "#0284c7", opacity: 0.35 },
      { offset: "100%", color: "#fef08a", opacity: 0.95 }
    ]);

    const filterSoft = document.createElementNS(SVG_NS, "filter");
    filterSoft.setAttribute("id", "filter-drop-shadow-soft");
    filterSoft.setAttribute("x", "-15%");
    filterSoft.setAttribute("y", "-15%");
    filterSoft.setAttribute("width", "130%");
    filterSoft.setAttribute("height", "130%");
    const dropSoft = document.createElementNS(SVG_NS, "feDropShadow");
    dropSoft.setAttribute("dx", "0");
    dropSoft.setAttribute("dy", "3");
    dropSoft.setAttribute("stdDeviation", "4");
    dropSoft.setAttribute("flood-color", "#000000");
    dropSoft.setAttribute("flood-opacity", "0.45");
    filterSoft.appendChild(dropSoft);
    defs.appendChild(filterSoft);

    const filter = document.createElementNS(SVG_NS, "filter");
    filter.setAttribute("id", "soft-shadow");
    filter.setAttribute("x", "-10%");
    filter.setAttribute("y", "-10%");
    filter.setAttribute("width", "120%");
    filter.setAttribute("height", "125%");
    const drop = document.createElementNS(SVG_NS, "feDropShadow");
    drop.setAttribute("dx", "0");
    drop.setAttribute("dy", "2");
    drop.setAttribute("stdDeviation", "3");
    drop.setAttribute("flood-color", "#020617");
    drop.setAttribute("flood-opacity", "0.45");
    filter.appendChild(drop);
    defs.appendChild(filter);

    svgEl.appendChild(defs);
  }

  // 醫療專業狀態步驟膠囊（安全渲染於 y <= 410）
  function drawStepPills(ctx, steps, u) {
    if (!Array.isArray(steps) || steps.length === 0) return;
    const sx = [180, 400, 620];
    const st = [0.05, 0.38, 0.72];
    for (let s = 0; s < 3; s++) {
      const text = steps[s];
      if (!text) continue;
      const isCurrent = u >= st[s] && (s === 2 || u < st[s + 1]);
      const isPassed = u >= st[s];
      const pillX = sx[s] - 85;
      const pillY = 374;
      const pillW = 170;
      const pillH = 30;

      // 膠囊底板（套用精緻漸層與微陰影濾鏡）
      ctx.rect({
        x: pillX,
        y: pillY,
        width: pillW,
        height: pillH,
        rx: 15,
        fill: isCurrent ? "url(#grad-pill-active)" : isPassed ? "url(#grad-pill-passed)" : "url(#grad-pill-idle)",
        stroke: isCurrent ? PALETTE.ok : isPassed ? "#38bdf8" : "#334155",
        "stroke-width": isCurrent ? 2 : 1.2,
        filter: isCurrent ? "url(#soft-shadow)" : undefined,
        opacity: isPassed ? 1.0 : 0.45
      });

      // 呼吸指示圓點
      const dotFill = isCurrent ? PALETTE.ok : isPassed ? "#38bdf8" : "#64748b";
      ctx.circle({
        cx: pillX + 16,
        cy: pillY + 15,
        r: isCurrent ? 4 : 3,
        fill: dotFill,
        opacity: isPassed ? 1.0 : 0.5
      });

      // 標籤文字 (安全區 y <= 410)
      ctx.text(
        {
          x: pillX + 28,
          y: pillY + 19,
          "text-anchor": "start",
          "font-size": 13,
          "font-weight": isCurrent ? "bold" : "normal",
          fill: isCurrent ? "#ffffff" : isPassed ? "#cbd5e1" : "#64748b",
          opacity: isPassed ? 1.0 : 0.5
        },
        text
      );
    }
  }

  // Blueprint 1: 流程圖解（抽取與純化）
  function drawProcessDiagram(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    // 左側組織來源
    const sourceFill = ctx.palette(params.source.fill, PALETTE.skin);
    ctx.rect({ x: 50, y: 100, width: 200, height: 250, rx: 14, fill: sourceFill, stroke: "#cbd5e1", "stroke-width": 2 });
    ctx.rect({ x: 65, y: 140, width: 170, height: 170, rx: 10, fill: "url(#grad-tissue-subsurface)", stroke: "#f6b93b", "stroke-width": 1.5 });
    ctx.text({ x: 150, y: 235, "text-anchor": "middle", "font-size": 16, "font-weight": "bold", fill: "#8a6d00" }, params.source.label);

    // 抽取針管（往返伸縮由進度 u 正弦波計算，純函式）
    const shift = Math.sin(u * Math.PI * 4) * 16;
    ctx.rect({ x: 185 + shift, y: 220, width: 110, height: 10, rx: 4, fill: "#94a3b8" });
    ctx.rect({ x: 290 + shift, y: 215, width: 26, height: 20, rx: 4, fill: "#475569" });

    // 沿弧線流向右側容器的粒子（注入有機布朗微擾）
    const particleCount = params.particles;
    for (let i = 0; i < particleCount; i++) {
      const pOffset = i / particleCount;
      const progress = (u * 2.2 + pOffset) % 1.0;
      if (u < 0.65) {
        const jitter = ctx.motion ? ctx.motion.brownian(particleCount, i, u, 3.0) : { dx: 0, dy: 0 };
        const px = 280 + progress * 290 + jitter.dx;
        const arc = Math.sin(progress * Math.PI) * 55;
        const py = 225 - arc + progress * (115 - 225) + jitter.dy;
        let alpha = 1.0;
        if (progress < 0.12) alpha = progress / 0.12;
        if (progress > 0.88) alpha = (1.0 - progress) / 0.12;
        ctx.circle({ cx: px, cy: py, r: 5.5, fill: PALETTE.fat, stroke: "#ffffff", "stroke-width": 1.5, opacity: Math.max(0, alpha) });
      }
    }

    // 右側離心容器與頂蓋
    ctx.rect({ x: 592, y: 72, width: 40, height: 16, rx: 4, fill: "#475569", stroke: "#64748b" });
    ctx.rect({ x: 570, y: 85, width: 84, height: 270, rx: 24, fill: "#0f172a", stroke: "#64748b", "stroke-width": 3 });

    // 容器分層
    const layers = params.container_layers;
    let totalWeight = 0;
    for (let i = 0; i < layers.length; i++) {
      totalWeight += layers[i].weight;
    }
    if (totalWeight <= 0) totalWeight = 1;

    const innerX = 575;
    const innerW = 74;
    const innerTotalH = 250;
    const innerBottom = 345;

    if (u < 0.4) {
      const fillHeight = innerTotalH * Math.min(1, u / 0.35);
      ctx.rect({ x: innerX, y: innerBottom - fillHeight, width: innerW, height: fillHeight, fill: "url(#grad-tissue-subsurface)", opacity: 0.95 });
    } else {
      const stratProgress = Math.min(1, (u - 0.4) / 0.35);
      let currentTop = innerBottom - innerTotalH * stratProgress;
      for (let i = 0; i < layers.length; i++) {
        const layer = layers[i];
        const layerH = (layer.weight / totalWeight) * innerTotalH * stratProgress;
        const color = layer.keep ? "url(#grad-tissue-subsurface)" : ctx.palette(layer.fill, PALETTE.fat);
        ctx.rect({ x: innerX, y: currentTop, width: innerW, height: layerH, fill: color });

        // 保留層脈衝光環（u 達 0.75 後呼吸律動亮起）
        if (layer.keep && u >= 0.75) {
          const pulse = ctx.motion ? ctx.motion.breathing(u, 2.5, 0.35) : (0.5 + 0.5 * Math.sin((u - 0.75) * Math.PI * 6));
          ctx.rect({
            x: innerX - 6,
            y: currentTop - 2,
            width: innerW + 12,
            height: layerH + 4,
            rx: 6,
            fill: "url(#grad-healing-glow)",
            stroke: PALETTE.ok,
            "stroke-width": 3,
            opacity: clampNumber(0.35 + 0.45 * (pulse - 1.0), 0.15, 0.9)
          });
        }
        currentTop += layerH;
      }
    }

    // 步驟說明標籤（全部 y <= 410）
    const steps = params.step_labels;
    if (steps[0]) {
      const op1 = u >= 0.05 ? Math.min(1, (u - 0.05) / 0.15) : 0;
      ctx.text({ x: 150, y: 395, "text-anchor": "middle", "font-size": 15, fill: "#cfe0f5", opacity: op1 }, steps[0]);
    }
    if (steps[1]) {
      const op2 = u >= 0.42 ? Math.min(1, (u - 0.42) / 0.15) : 0;
      ctx.text({ x: 612, y: 395, "text-anchor": "middle", "font-size": 15, fill: "#cfe0f5", opacity: op2 }, steps[1]);
    }
    if (steps[2]) {
      const op3 = u >= 0.75 ? Math.min(1, (u - 0.75) / 0.15) : 0;
      ctx.text({ x: 380, y: 395, "text-anchor": "middle", "font-size": 16, "font-weight": "bold", fill: PALETTE.ok, opacity: op3 }, steps[2]);
    }
  }

  // Blueprint 2: 對照圖解（少量多層次 vs 單處過量）
  // 各調色盤代號對應的描邊色（只存引擎內，不接受外部色碼）
  const STROKE_FOR = {
    fat: "#d97706", oil: "#ca8a04", blood: "#b91c1c", skin: "#c08a6b", neutral: "#64748b",
    accent: "#2563eb", warn: "#b91c1c", ok: "#15803d", gel: "#0f766e", pale: "#94a3b8"
  };
  function strokeFor(token) {
    return STROKE_FOR[token] || STROKE_FOR.fat;
  }

  // Phase 35-03：基層醫療專屬病理誘因（左）與日常防護（右）對照模式、三種基層病程 connectors
  const CONTRAST_LEFT_BASE = ["mucosal_irritant_surge", "metabolic_mechanical_overload"];
  const CONTRAST_RIGHT_BASE = ["barrier_hydration_shield", "lifestyle_homeostasis_load"];
  const TIMELINE_BASE = ["mucosal_clearance", "homeostasis_control", "structural_rehab"];
  const CLINICAL_BADGES = ["階段一·急性反應", "階段二·調控修復", "階段三·穩定維持"];

  // 連續平滑函式（僅用於本區塊；確保相鄰影格位移有界）
  function bsSmooth(x) {
    const c = Math.max(0, Math.min(1, x));
    return c * c * (3 - 2 * c);
  }

  function bsRamp(u, a, b) {
    return bsSmooth((u - a) / (b - a));
  }

  // 以正弦波產生單一 path 的 d 字串（一個元素，避免配對錯誤）
  function bsWave(x0, x1, y0, amp, freq, phase) {
    let d = "";
    for (let x = x0; x <= x1; x += 8) {
      d += (d ? " L" : "M") + x + " " + (y0 + amp * Math.sin(x * freq + phase)).toFixed(2);
    }
    return d;
  }

  // 左側：黏膜持續受刺激（外來刺激波衝擊受損黏膜，紅腫擴散與防線缺口）
  function drawContrastLeftMucosal(ctx, u) {
    const dmg = bsRamp(u, 0.0, 0.5);
    ctx.rect({ x: 70, y: 230, width: 280, height: 32, rx: 6, fill: "#fbe7d6", stroke: "#c79a7d", "stroke-width": 1 });
    ctx.rect({ x: 70, y: 230, width: 280, height: 32, rx: 6, fill: PALETTE.warn, opacity: 0.55 * dmg });
    ctx.ellipse({ cx: 210, cy: 231, rx: 8 + 52 * dmg, ry: 4 + 6 * dmg, fill: "#0f172a", opacity: 0.85 * dmg });
    for (let i = 0; i < 3; i++) {
      ctx.path({
        d: bsWave(70, 350, 180 + i * 18, 6 + 8 * dmg, 0.09, u * 10 + i * 1.2),
        fill: "none", stroke: PALETTE.warn, "stroke-width": 2, opacity: 0.75
      });
    }
    for (let i = 0; i < 6; i++) {
      ctx.circle({ cx: 110 + i * 40, cy: 150 + 30 * dmg, r: 3, fill: PALETTE.warn, opacity: 0.4 + 0.6 * dmg });
    }
  }

  // 左側：代謝失衡與力學超載（管腔高壓箭頭擠壓、沉積堆積與紅暈警示）
  function drawContrastLeftOverload(ctx, u) {
    const p = bsRamp(u, 0, 0.6);
    ctx.rect({ x: 80, y: 226, width: 260, height: 48, rx: 24, fill: "#3b4a5f", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.circle({ cx: 210, cy: 232, r: 30 + 50 * p, fill: PALETTE.warn, opacity: 0.25 * p });
    ctx.ellipse({ cx: 210, cy: 228, rx: 10 + 70 * p, ry: 4 + 14 * p, fill: PALETTE.oil, opacity: 0.9 });
    [-16, 0, 16].forEach(function (k) {
      const y = 250 + k;
      const x2 = 80 + 40 * p;
      ctx.line({ x1: 60, y1: y, x2: x2, y2: y, stroke: PALETTE.warn, "stroke-width": 3, "stroke-linecap": "round" });
      ctx.polygon({ points: x2 + "," + y + " " + (x2 - 9) + "," + (y - 6) + " " + (x2 - 9) + "," + (y + 6), fill: PALETTE.warn });
    });
  }

  // 右側：阻隔誘因與保濕修復護盾（翠綠弧形防護，底層平順修復，無注射套管）
  function drawContrastRightBarrier(ctx, u) {
    const r = bsRamp(u, 0.0, 0.6);
    const h = bsRamp(u, 0.3, 1.0);
    ctx.rect({ x: 440, y: 230, width: 280, height: 32, rx: 6, fill: "#fbe7d6", stroke: "#c79a7d", "stroke-width": 1 });
    ctx.rect({ x: 440, y: 230, width: 280, height: 32, rx: 6, fill: PALETTE.ok, opacity: 0.55 * h });
    ctx.path({ d: "M480 215 Q580 " + (200 - 60 * r).toFixed(2) + " 700 215 L700 230 L480 230 Z", fill: PALETTE.gel, opacity: 0.15 * r });
    ctx.path({ d: "M480 215 Q580 " + (200 - 60 * r).toFixed(2) + " 700 215", fill: "none", stroke: PALETTE.ok, "stroke-width": 6, opacity: 0.9 * r });
    for (let i = 0; i < 2; i++) {
      ctx.path({
        d: bsWave(440, 720, 150 + i * 16, 6 * (1 - 0.8 * r), 0.09, u * 10 + i),
        fill: "none", stroke: PALETTE.warn, "stroke-width": 2, opacity: 0.7 * (1 - r)
      });
    }
    ctx.circle({ cx: 580, cy: 246, r: 40 + 8 * Math.sin(u * Math.PI * 4), fill: PALETTE.gel, opacity: 0.12 });
  }

  // 右側：作息飲食調控與力學減壓平衡（傾斜天平隨調控回正，雙向平衡流線，無注射套管）
  function drawContrastRightBalance(ctx, u) {
    const s = bsRamp(u, 0, 1);
    const th = 10 * (1 - s);
    const g = ctx.group({ transform: "rotate(" + th.toFixed(2) + " 590 228)" });
    ctx.rect({ x: 490, y: 222, width: 200, height: 12, rx: 6, fill: "#64748b" }, g);
    ctx.circle({ cx: 500, cy: 228, r: 12, fill: PALETTE.accent }, g);
    ctx.circle({ cx: 680, cy: 228, r: 12, fill: PALETTE.accent }, g);
    ctx.polygon({ points: "590,240 574,300 606,300", fill: PALETTE.neutral });
    ctx.rect({ x: 455, y: 250, width: 10, height: 50, fill: PALETTE.pale, opacity: 0.8 });
    ctx.rect({ x: 715, y: 250, width: 10, height: 50, fill: PALETTE.pale, opacity: 0.8 });
    [185, 280].forEach(function (y) {
      ctx.line({
        x1: 450, y1: y, x2: 730, y2: y, stroke: "#38bdf8", "stroke-width": 2,
        "stroke-dasharray": "10 8", "stroke-dashoffset": (-u * 400).toFixed(1), opacity: 0.7
      });
    });
  }

  // 基層病程：黏膜急性感染清除（發炎 -> 免疫清除 -> 屏障修復）
  function drawTimelineMucosal(ctx, u) {
    const inflam = bsRamp(u, 0, 0.3) * (1 - bsRamp(u, 0.35, 0.7));
    const clr = bsRamp(u, 0.3, 0.7);
    const rep = bsRamp(u, 0.7, 1.0);
    ctx.rect({ x: 80, y: 262, width: 640, height: 56, rx: 10, fill: "#e8c9a8", opacity: 0.6 });
    ctx.rect({ x: 80, y: 236, width: 640, height: 30, rx: 8, fill: "#fbe7d6", stroke: "#c79a7d", "stroke-width": 1 });
    ctx.rect({ x: 80, y: 236, width: 640, height: 30, rx: 8, fill: PALETTE.warn, opacity: 0.5 * inflam });
    ctx.path({ d: bsWave(80, 720, 236, -6 * inflam, 0.05, 0), fill: "none", stroke: "#f87171", "stroke-width": 3 });
    ctx.rect({ x: 80, y: 234, width: 640, height: 4, fill: PALETTE.ok, opacity: rep });
    for (let i = 0; i < 9; i++) {
      const y0 = 180 + (i % 3) * 8;
      ctx.circle({
        cx: 150 + i * 60 + (i % 2 ? 10 : -10), cy: y0 + 40 * bsRamp(u, 0, 0.3), r: 5, fill: PALETTE.warn,
        opacity: 0.95 * (1 - clr)
      });
    }
    for (let i = 0; i < 6; i++) {
      ctx.circle({ cx: 170 + i * 90, cy: 300 - 60 * clr, r: 4, fill: PALETTE.ok, opacity: clr * (1 - 0.6 * rep) });
    }
  }

  // 基層病程：慢性生理指標穩定（波動越界 -> 規律調控收斂 -> 穩定於安全帶內，右側保護盾）
  function drawTimelineHomeostasis(ctx, u) {
    const s = bsRamp(u, 0, 1);
    ctx.rect({ x: 80, y: 190, width: 640, height: 52, rx: 8, fill: PALETTE.ok, opacity: 0.16, stroke: PALETTE.ok, "stroke-width": 1.5, "stroke-dasharray": "6 5" });
    ctx.path({ d: bsWave(80, 720, 216, 58 * (1 - s) + 5, 0.035, u * 8 * Math.PI), fill: "none", stroke: "#38bdf8", "stroke-width": 3 });
    ctx.path({
      d: "M680 120 L712 130 L712 180 Q712 200 680 210 Q648 200 648 180 L648 130 Z",
      fill: PALETTE.gel, opacity: 0.22 * s, stroke: PALETTE.ok, "stroke-width": 2
    });
  }

  // 基層病程：肌肉骨骼力學軸線與肌腱支撐（受力歪斜 -> 減壓復健 -> 對稱支撐）
  function drawTimelineStructural(ctx, u) {
    const t = bsRamp(u, 0, 1);
    ctx.ellipse({ cx: 400, cy: 220, rx: 90, ry: 60, fill: PALETTE.warn, opacity: 0.35 * (1 - t) });
    const g = ctx.group({ transform: "rotate(" + (12 * (1 - t)).toFixed(2) + " 400 220)" });
    [130, 190, 250, 310].forEach(function (y) {
      ctx.rect({ x: 360, y: y, width: 80, height: 30, rx: 6, fill: "#e2e8f0", stroke: "#94a3b8", "stroke-width": 1.5 }, g);
    });
    ctx.line({ x1: 400, y1: 120, x2: 400, y2: 320, stroke: "#cbd5e1", "stroke-width": 4 }, g);
    ctx.line({ x1: 340, y1: 130, x2: 340, y2: 320, stroke: "#fbbf24", "stroke-width": 3, opacity: 0.8 }, g);
    ctx.line({ x1: 460, y1: 130, x2: 460, y2: 320, stroke: "#fbbf24", "stroke-width": 3, opacity: 0.8 }, g);
    ctx.rect({ x: 240, y: 230 - 40 * t, width: 24, height: 60 * t + 10, rx: 6, fill: PALETTE.ok, opacity: 0.6 });
    ctx.rect({ x: 536, y: 230 - 40 * t, width: 24, height: 60 * t + 10, rx: 6, fill: PALETTE.ok, opacity: 0.6 });
  }

  function drawContrastLeftBase(ctx, mode, u) {
    if (mode === "mucosal_irritant_surge") drawContrastLeftMucosal(ctx, u);
    else drawContrastLeftOverload(ctx, u);
  }

  function drawContrastRightBase(ctx, mode, u) {
    if (mode === "barrier_hydration_shield") drawContrastRightBarrier(ctx, u);
    else drawContrastRightBalance(ctx, u);
  }

  function drawTimelineBase(ctx, connector, u) {
    if (connector === "mucosal_clearance") drawTimelineMucosal(ctx, u);
    else if (connector === "homeostasis_control") drawTimelineHomeostasis(ctx, u);
    else drawTimelineStructural(ctx, u);
  }

  // Phase 33 & Phase 39 & Phase 40：專科列舉常數（與 src/visual/blueprints.py 規格一致；白名單與繪製共用）
  const CONTRAST_LEFT_SPECIALTY = [
    "tissue_trauma_torn_vessel", "scar_contracture_ectropion", "silicone_extrusion_erythema", "capsular_contracture_ball", "nodule_clumping",
    "dental_caries_erosion", "tcm_qi_stagnation", "metabolic_insulin_resistance",
    "vitreous_drusen_degeneration", "airway_laryngeal_edema", "venous_plexus_reflux", "periodontal_bone_defect", "tcm_deep_adhesion"
  ];
  const CONTRAST_RIGHT_SPECIALTY = [
    "ultrasonic_emulsification", "transconjunctival_fat_reposition", "cartilage_triangular_strut", "dual_plane_natural_teardrop", "micro_droplet_diffusion",
    "dental_sealing_restoration", "tcm_acupuncture_flow", "metabolic_glycemic_control",
    "optical_barrier_shield", "airway_patency_restore", "venous_ligation_clear", "gtr_guided_regeneration", "acupotomy_micro_release"
  ];
  const TIMELINE_SPECIALTY = [
    "bone_healing", "bruise_metabolism", "scar_maturation", "nerve_regeneration", "skin_retraction",
    "dental_pulp_healing", "tcm_meridian_harmony", "metabolic_vessel_stabilization",
    "retinal_epithelium_repair", "airway_mucosa_calm", "pelvic_microflow_restore", "bone_graft_integration", "meridian_unblock_healing"
  ];
  const CONTRAST_LEFT_MODES = ["mass", "scattered", "wide_incision", "thermal_spread"].concat(CONTRAST_LEFT_SPECIALTY, CONTRAST_LEFT_BASE);
  const CONTRAST_RIGHT_MODES = ["layered", "mass", "minimal_incision", "targeted_energy"].concat(CONTRAST_RIGHT_SPECIALTY, CONTRAST_RIGHT_BASE);
  const TIMELINE_CONNECTORS = ["vessels", "none", "wound_healing", "collagen_remodeling"].concat(TIMELINE_SPECIALTY, TIMELINE_BASE);
  const TIMELINE_UNIT_EFFECTS = ["mature", "fade", "steady", "glow_restored"];

  // Phase 33 場景 2：左側（傳統處置／病理風險）專科繪製。u 為進度，皆為純函式。
  function drawContrastLeftSpecialty(ctx, mode, u) {
    if (mode === "tissue_trauma_torn_vessel") {
      // 粗鈍管盲吸：管身往返，撕裂血管發紫、皮下凹凸不平
      const sway = Math.sin(u * Math.PI * 4) * 10;
      ctx.line({ x1: 120 + sway, y1: 128, x2: 205 + sway, y2: 235, stroke: "#cbd5e1", "stroke-width": 9, "stroke-linecap": "round" });
      const tearU = Math.max(0, Math.min(1, (u - 0.2) / 0.5));
      ctx.path({ d: "M 150 230 Q 175 205 205 232", fill: "none", stroke: "#b91c1c", "stroke-width": 2.5, opacity: tearU });
      ctx.path({ d: "M 240 226 Q 262 250 236 268", fill: "none", stroke: "#b91c1c", "stroke-width": 2.5, opacity: tearU });
      ctx.circle({ cx: 200, cy: 250, r: 46 * tearU, fill: "#6d28d9", opacity: 0.32 });
      ctx.path({ d: "M 80 330 Q 110 306 140 330 T 200 330 T 260 330 T 340 330", fill: "none", stroke: "#94a3b8", "stroke-width": 2 });
    } else if (mode === "scar_contracture_ectropion") {
      // 外切口疤痕攣縮：牽拉下瞼外翻，睫毛向下偏移
      const lidY = 196 + 26 * u;
      ctx.path({ d: "M 90 " + (lidY - 18) + " Q 210 " + (lidY - 50 + 26 * u) + " 330 " + (lidY - 18), fill: "none", stroke: "#cbd5e1", "stroke-width": 4 });
      ctx.path({ d: "M 110 " + (lidY + 14) + " Q 210 " + (lidY + 36) + " 310 " + (lidY + 14), fill: "none", stroke: "#b91c1c", "stroke-width": 6, opacity: 0.4 + 0.6 * u, "stroke-linecap": "round" });
      for (let i = 0; i < 3; i++) {
        const x = 150 + i * 60;
        ctx.line({ x1: x, y1: lidY + 30, x2: x, y2: lidY + 30 + 26 * u, stroke: "#fca5a5", "stroke-width": 2, "stroke-dasharray": "4 3", opacity: u });
      }
      for (let i = 0; i < 5; i++) {
        const x = 110 + i * 40;
        ctx.line({ x1: x, y1: lidY - 16, x2: x - 3, y2: lidY - 4 + 10 * u, stroke: "#94a3b8", "stroke-width": 2, "stroke-linecap": "round" });
      }
    } else if (mode === "silicone_extrusion_erythema") {
      // L 型矽膠假體：鼻尖壓迫發紅變薄，短鼻攣縮朝天
      ctx.path({ d: "M 160 150 L 160 290 L 270 290", fill: "none", stroke: "#e2e8f0", "stroke-width": 14, "stroke-linecap": "round", "stroke-linejoin": "round" });
      ctx.circle({ cx: 160, cy: 150, r: 18 + 8 * u, fill: "#ef4444", opacity: 0.25 + 0.45 * u });
      ctx.circle({ cx: 160, cy: 150, r: 26, fill: "none", stroke: "#fca5a5", "stroke-width": 2, "stroke-dasharray": "4 4", opacity: u });
      ctx.line({ x1: 270, y1: 290, x2: 270, y2: 250, stroke: "#f87171", "stroke-width": 3 });
      ctx.line({ x1: 270, y1: 250, x2: 262, y2: 260, stroke: "#f87171", "stroke-width": 3 });
      ctx.line({ x1: 270, y1: 250, x2: 278, y2: 260, stroke: "#f87171", "stroke-width": 3 });
    } else if (mode === "capsular_contracture_ball") {
      // 包膜攣縮：厚纖維莢膜收緊，假體球狀硬化移位
      const shift = 8 * u;
      ctx.circle({ cx: 210 + shift, cy: 240, r: 54, fill: "#e2e8f0", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.circle({ cx: 210 + shift, cy: 240, r: 66 - 6 * u, fill: "none", stroke: "#b91c1c", "stroke-width": 3 + 2 * u, opacity: 0.5 + 0.4 * u });
      for (let i = 0; i < 12; i++) {
        const a = i * Math.PI / 6;
        ctx.line({ x1: 210 + shift + Math.cos(a) * 56, y1: 240 + Math.sin(a) * 56, x2: 210 + shift + Math.cos(a) * (60 + 8 * u), y2: 240 + Math.sin(a) * (60 + 8 * u), stroke: "#fca5a5", "stroke-width": 1.5, opacity: u });
      }
    } else if (mode === "nodule_clumping") {
      // 大分子單點沉積：不規則硬塊微結節，表情牽動受阻
      ctx.line({ x1: 110, y1: 310, x2: 310, y2: 310, stroke: "#64748b", "stroke-width": 2, "stroke-dasharray": "5 4" });
      ctx.circle({ cx: 210, cy: 240, r: 6 + 30 * u, fill: "#fbbf24", opacity: 0.35 });
      for (let i = 0; i < 6; i++) {
        const ox = (deterministicHash(i, 17) - 0.5) * 60 * u;
        const oy = (deterministicHash(i, 19) - 0.5) * 50 * u;
        ctx.circle({ cx: 210 + ox, cy: 240 + oy, r: 4 + 6 * u * deterministicHash(i, 23), fill: "#f59e0b", stroke: "#fef3c7", "stroke-width": 1 });
      }
    } else if (mode === "dental_caries_erosion") {
      // 牙科齲齒酸蝕：牙釉質缺損穿孔，黑色細菌深蝕牙本質，牙髓神經炎性充血
      ctx.path({ d: "M 130 180 C 150 140 270 140 290 180 C 310 210 290 280 270 330 C 260 350 240 350 230 330 C 210 280 190 210 130 180 Z", fill: "#f1f5f9", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.path({ d: "M 180 230 C 190 210 230 210 240 230 C 250 250 240 310 230 330 C 220 310 210 250 180 230 Z", fill: "#dc2626", opacity: 0.6 + 0.4 * u });
      const r = 12 + 20 * u;
      ctx.ellipse({ cx: 210, cy: 155, rx: r, ry: r * 0.65, fill: "#0f172a", stroke: "#450a0a", "stroke-width": 2 });
      ctx.circle({ cx: 210, cy: 230, r: 18 * u, fill: "#ef4444", opacity: 0.45 });
    } else if (mode === "tcm_qi_stagnation") {
      // 中醫氣滯血瘀：經脈拘急攣縮，局部氣血凝滯暗沉，痛點結塊放射
      ctx.path({ d: "M 210 120 Q 170 210 230 260 T 210 350", fill: "none", stroke: "#64748b", "stroke-width": 4 });
      ctx.circle({ cx: 200, cy: 235, r: 16 + 22 * u, fill: "#450a0a", opacity: 0.75 + 0.25 * u });
      ctx.circle({ cx: 200, cy: 235, r: 28 + 14 * u, fill: "none", stroke: "#b91c1c", "stroke-width": 2, "stroke-dasharray": "4 4", opacity: 0.8 });
      for (let i = 0; i < 6; i++) {
        const rad = i * Math.PI / 3;
        ctx.line({
          x1: 200 + Math.cos(rad) * 22, y1: 235 + Math.sin(rad) * 22,
          x2: 200 + Math.cos(rad) * (34 + 10 * u), y2: 235 + Math.sin(rad) * (34 + 10 * u),
          stroke: "#f87171", "stroke-width": 2, opacity: u
        });
      }
    } else if (mode === "metabolic_insulin_resistance") {
      // 內分泌胰島素阻抗：血管內壁糖化增厚，受體失活屏障阻隔，高糖微環境毒性
      ctx.rect({ x: 100, y: 190, width: 220, height: 110, rx: 8, fill: "#1e293b", stroke: "#475569", "stroke-width": 2 });
      ctx.rect({ x: 100, y: 190, width: 220, height: 16 + 12 * u, rx: 4, fill: "#b45309", opacity: 0.85 });
      ctx.line({ x1: 190, y1: 155, x2: 230, y2: 185, stroke: "#ef4444", "stroke-width": 3 });
      ctx.line({ x1: 230, y1: 155, x2: 190, y2: 185, stroke: "#ef4444", "stroke-width": 3 });
      for (let i = 0; i < 8; i++) {
        const gx = 120 + (i % 4) * 50;
        const gy = 230 + Math.floor(i / 4) * 35;
        ctx.circle({ cx: gx, cy: gy, r: 6, fill: "#eab308", opacity: 0.4 + 0.5 * u });
      }
    } else if (mode === "vitreous_drusen_degeneration") {
      // 眼底黃斑玻璃疣與玻璃體混濁：色素上皮層微小玻璃疣沉積，玻璃體懸浮暗點
      ctx.path({ d: "M 100 180 C 130 140 290 140 320 180 C 330 250 290 320 210 330 C 130 320 90 250 100 180 Z", fill: "#0f172a", stroke: "#475569", "stroke-width": 2 });
      ctx.path({ d: "M 120 220 Q 210 310 300 220", fill: "none", stroke: "#eab308", "stroke-width": 4 });
      for (let d = 0; d < 6; d++) {
        const dx = 150 + d * 24;
        const dy = 265 - Math.sin((d / 5) * Math.PI) * 20;
        ctx.circle({ cx: dx, cy: dy, r: 3 + 2 * u, fill: "#facc15", stroke: "#713f12", "stroke-width": 1 });
      }
      for (let f = 0; f < 4; f++) {
        const fx = 160 + f * 30 + Math.sin(u * Math.PI * 2 + f) * 8;
        const fy = 190 + (f % 2) * 25;
        ctx.circle({ cx: fx, cy: fy, r: 4, fill: "#334155", opacity: 0.7 });
      }
    } else if (mode === "airway_laryngeal_edema") {
      // 氣道喉頭水腫狹窄：聲門黏膜充血肥厚，兩側氣道受壓縮窄
      ctx.rect({ x: 130, y: 150, width: 160, height: 180, rx: 12, fill: "#1e293b", stroke: "#64748b", "stroke-width": 2 });
      const edema = 25 * u;
      ctx.path({ d: "M 130 170 Q " + (170 + edema) + " 240 130 310", fill: "#ef4444", opacity: 0.8 });
      ctx.path({ d: "M 290 170 Q " + (250 - edema) + " 240 290 310", fill: "#ef4444", opacity: 0.8 });
      ctx.line({ x1: 210, y1: 160, x2: 210, y2: 320, stroke: "#38bdf8", "stroke-width": Math.max(2, 8 - 6 * u), "stroke-dasharray": "3 3" });
    } else if (mode === "venous_plexus_reflux") {
      // 蔓狀靜脈叢逆流怒張：瓣膜不全血液瘀滯，靜脈管腔迂曲盤旋
      for (let v = 0; v < 4; v++) {
        const vx = 160 + v * 30;
        ctx.path({ d: "M " + vx + " 150 Q " + (vx + 18) + " 200 " + vx + " 240 T " + (vx + 15) + " 320", fill: "none", stroke: "#3b82f6", "stroke-width": 5 + 4 * u, opacity: 0.85 });
      }
      ctx.ellipse({ cx: 210, cy: 240, rx: 35 * u, ry: 20 * u, fill: "#1e3a8a", opacity: 0.5 });
    } else if (mode === "periodontal_bone_defect") {
      // 牙周骨內袋吸收缺損：牙根表面牙周袋向下破壞，齒槽骨呈角狀吸收
      ctx.rect({ x: 180, y: 140, width: 60, height: 160, rx: 4, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.path({ d: "M 140 220 L 180 " + (220 + 50 * u) + " L 180 300 L 140 300 Z", fill: "#7f1d1d", opacity: 0.8 });
      ctx.path({ d: "M 280 220 L 240 " + (220 + 40 * u) + " L 240 300 L 280 300 Z", fill: "#7f1d1d", opacity: 0.8 });
    } else if (mode === "tcm_deep_adhesion") {
      // 中醫經筋深部沾黏：深層肌肉纖維沾黏緻密，筋結壓迫絡脈
      ctx.line({ x1: 130, y1: 170, x2: 290, y2: 170, stroke: "#64748b", "stroke-width": 3 });
      ctx.line({ x1: 130, y1: 310, x2: 290, y2: 310, stroke: "#64748b", "stroke-width": 3 });
      for (let s = 0; s < 7; s++) {
        const sx = 150 + s * 20;
        ctx.line({ x1: sx, y1: 170, x2: sx + (s % 2 === 0 ? 10 : -10), y2: 310, stroke: "#475569", "stroke-width": 2 });
      }
      ctx.circle({ cx: 210, cy: 240, r: 18 + 12 * u, fill: "#78350f", stroke: "#b45309", "stroke-width": 2, opacity: 0.9 });
    }
  }

  // Phase 33 場景 2：右側（微創優勢／精準處置）專科繪製
  function drawContrastRightSpecialty(ctx, mode, u) {
    if (mode === "ultrasonic_emulsification") {
      // 超音波乳化：探頭共振波紋，脂肪乳化為微滴，保留直立結締纖維
      ctx.rect({ x: 578, y: 130, width: 24, height: 14, rx: 4, fill: "#94a3b8" });
      for (let w = 0; w < 3; w++) {
        const phase = (u * 2 + w / 3) % 1;
        ctx.circle({ cx: 590, cy: 144, r: 10 + 30 * phase, fill: "none", stroke: "#38bdf8", "stroke-width": 1.5, opacity: 0.6 * (1 - phase) });
      }
      for (let i = 0; i < 14; i++) {
        const x = 470 + deterministicHash(i, 29) * 240;
        const y = 220 + deterministicHash(i, 31) * 90;
        const appear = Math.min(1, Math.max(0, u * 1.6 - i / 20));
        ctx.circle({ cx: x, cy: y, r: 2.2 * appear, fill: "#fde68a", opacity: 0.9 * appear });
      }
      for (let f = 0; f < 6; f++) {
        const x = 460 + f * 50;
        ctx.line({ x1: x, y1: 190, x2: x, y2: 330, stroke: "#94a3b8", "stroke-width": 1.2, opacity: 0.6 });
      }
    } else if (mode === "transconjunctival_fat_reposition") {
      // 經結膜內切：眶隔脂肪滑移平鋪於淚溝，表面平順無外疤
      ctx.line({ x1: 520, y1: 196, x2: 556, y2: 196, stroke: "#4ade80", "stroke-width": 2.5, "stroke-linecap": "round" });
      ctx.circle({ cx: 610 - 30 * u, cy: 300 - 52 * u, r: 26, fill: "#fde68a", stroke: "#eab308", "stroke-width": 2, opacity: 0.85 });
      ctx.path({ d: "M 460 240 Q 520 " + (300 + 40 * (1 - u)) + " 600 290", fill: "none", stroke: "#94a3b8", "stroke-width": 2.5 });
    } else if (mode === "cartilage_triangular_strut") {
      // 自體軟骨三角支架：海鷗線支撐與力學分散
      ctx.path({ d: "M 590 150 L 530 300 L 650 300 Z", fill: "#fde68a", opacity: 0.2 + 0.35 * u, stroke: "#fde68a", "stroke-width": 2 });
      ctx.path({ d: "M 520 282 Q 590 230 660 282", fill: "none", stroke: "#facc15", "stroke-width": 3, opacity: u });
      for (let i = 0; i < 3; i++) {
        const x = 560 + i * 30;
        ctx.line({ x1: x, y1: 330, x2: x, y2: 340 + 10 * u, stroke: "#94a3b8", "stroke-width": 2, opacity: u });
      }
    } else if (mode === "dual_plane_natural_teardrop") {
      // 雙平面：胸大肌上緣平順過渡，下極如自然水滴垂墜
      ctx.path({ d: "M 440 300 Q 590 268 740 300", fill: "none", stroke: "#94a3b8", "stroke-width": 2, "stroke-dasharray": "6 4" });
      const w = 40 + 30 * u;
      ctx.path({
        d: "M 590 190 C " + (590 + w * 0.6) + " 200 " + (590 + w) + " 270 " + (590 + w) + " 300 C " + (590 + w) + " 340 " + (590 + w * 0.5) + " 355 590 355 C " + (590 - w * 0.5) + " 355 " + (590 - w) + " 340 " + (590 - w) + " 300 C " + (590 - w) + " 270 " + (590 - w * 0.6) + " 200 590 190 Z",
        fill: "#e2e8f0", opacity: 0.35 + 0.5 * u, stroke: "#cbd5e1", "stroke-width": 2
      });
    } else if (mode === "micro_droplet_diffusion") {
      // 鈍針多層微滴：由聚集散佈為均勻分布，與周圍組織平順融合
      for (let i = 0; i < 24; i++) {
        const sx = 470 + deterministicHash(i, 37) * 240;
        const sy = 150 + deterministicHash(i, 41) * 160;
        const gx = 480 + (i % 6) * 40;
        const gy = 170 + Math.floor(i / 6) * 40;
        ctx.circle({ cx: sx + (gx - sx) * u, cy: sy + (gy - sy) * u, r: 3, fill: "#a5f3fc", opacity: 0.4 + 0.5 * u });
      }
    } else if (mode === "dental_sealing_restoration") {
      // 牙科封填修復：階梯式光固化樹脂密封，阻斷外界刺激，牙神經平穩受護
      ctx.path({ d: "M 530 180 C 550 140 670 140 690 180 C 710 210 690 280 670 330 C 660 350 640 350 630 330 C 610 280 590 210 530 180 Z", fill: "#f1f5f9", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.path({ d: "M 580 230 C 590 210 630 210 640 230 C 650 250 640 310 630 330 C 620 310 610 250 580 230 Z", fill: "#ec4899", opacity: 0.6 });
      const fillU = Math.min(1, u * 1.3);
      ctx.ellipse({ cx: 610, cy: 158, rx: 26 * fillU, ry: 12 * fillU, fill: "#38bdf8", stroke: "#0284c7", "stroke-width": 2, opacity: 0.9 });
      ctx.circle({ cx: 610, cy: 158, r: 35, fill: "none", stroke: "#67e8f9", "stroke-width": 1.5, opacity: 0.4 + 0.5 * u });
    } else if (mode === "tcm_acupuncture_flow") {
      // 中醫針灸疏通：金針深透入穴，得氣感應循經傳導，微光波紋調和氣血
      ctx.path({ d: "M 610 120 Q 570 210 630 260 T 610 350", fill: "none", stroke: "#38bdf8", "stroke-width": 4, opacity: 0.9 });
      ctx.line({ x1: 540, y1: 150, x2: 605, y2: 228, stroke: "#facc15", "stroke-width": 2.5, "stroke-linecap": "round" });
      for (let w = 0; w < 3; w++) {
        const waveR = 10 + 35 * ((u * 1.5 + w / 3) % 1);
        ctx.circle({ cx: 610, cy: 235, r: waveR, fill: "none", stroke: "#4ade80", "stroke-width": 1.5, opacity: Math.max(0, 0.7 - waveR / 50) });
      }
      ctx.circle({ cx: 610, cy: 235, r: 7, fill: "#22c55e" });
    } else if (mode === "metabolic_glycemic_control") {
      // 內分泌血糖平穩：受體高靈敏結合，葡萄糖轉運蛋白通道開放，微血管內皮平整
      ctx.rect({ x: 500, y: 190, width: 220, height: 110, rx: 8, fill: "#1e293b", stroke: "#22c55e", "stroke-width": 2 });
      ctx.rect({ x: 500, y: 190, width: 220, height: 12, rx: 4, fill: "#10b981", opacity: 0.7 });
      for (let c = 0; c < 3; c++) {
        const cx = 540 + c * 60;
        ctx.line({ x1: cx, y1: 175, x2: cx, y2: 215, stroke: "#38bdf8", "stroke-width": 3, "stroke-linecap": "round" });
        ctx.circle({ cx: cx, cy: 200 + 40 * u, r: 5, fill: "#a7f3d0", opacity: 0.85 });
      }
    } else if (mode === "optical_barrier_shield") {
      // 視網膜光學屏障保護：抗氧化防護網覆蓋，色素上皮代謝平順穩定
      ctx.path({ d: "M 500 180 C 530 140 690 140 720 180 C 730 250 690 320 610 330 C 530 320 490 250 500 180 Z", fill: "#0f172a", stroke: "#22c55e", "stroke-width": 2 });
      ctx.path({ d: "M 520 220 Q 610 310 700 220", fill: "none", stroke: "#22c55e", "stroke-width": 5 });
      ctx.circle({ cx: 610, cy: 235, r: 40 * u, fill: "none", stroke: "#38bdf8", "stroke-width": 2, opacity: 0.7 });
      for (let s = 0; s < 6; s++) {
        const sx = 550 + s * 24;
        const sy = 265 - Math.sin((s / 5) * Math.PI) * 20;
        ctx.circle({ cx: sx, cy: sy, r: 3, fill: "#86efac" });
      }
    } else if (mode === "airway_patency_restore") {
      // 氣道水腫消退通暢：喉頭充血消退，氣道截面擴大恢復呼吸順暢
      ctx.rect({ x: 530, y: 150, width: 160, height: 180, rx: 12, fill: "#1e293b", stroke: "#22c55e", "stroke-width": 2 });
      const lumen = 35 * u;
      ctx.path({ d: "M 530 170 Q " + (550 - lumen * 0.3) + " 240 530 310", fill: "#22c55e", opacity: 0.4 });
      ctx.path({ d: "M 690 170 Q " + (670 + lumen * 0.3) + " 240 690 310", fill: "#22c55e", opacity: 0.4 });
      ctx.line({ x1: 610, y1: 160, x2: 610, y2: 320, stroke: "#38bdf8", "stroke-width": 12 + 10 * u });
    } else if (mode === "venous_ligation_clear") {
      // 微創靜脈結紮排空：阻斷異常逆流血管，側支循環建立深部減壓
      for (let v = 0; v < 4; v++) {
        const vx = 560 + v * 30;
        ctx.line({ x1: vx, y1: 150, x2: vx, y2: 320, stroke: "#60a5fa", "stroke-width": 3, "stroke-dasharray": "4 4" });
      }
      ctx.rect({ x: 550, y: 220, width: 110, height: 16, rx: 4, fill: "#facc15", stroke: "#ca8a04", "stroke-width": 1.5 });
      ctx.text({ x: 605, y: 232, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#713f12" }, "阻斷返流");
    } else if (mode === "gtr_guided_regeneration") {
      // GTR 引導組織再生：再生屏障膜阻擋上皮細胞長入，引導齒槽骨定向生長
      ctx.rect({ x: 580, y: 140, width: 60, height: 160, rx: 4, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.line({ x1: 540, y1: 200, x2: 540, y2: 300, stroke: "#38bdf8", "stroke-width": 4 });
      ctx.line({ x1: 680, y1: 200, x2: 680, y2: 300, stroke: "#38bdf8", "stroke-width": 4 });
      ctx.rect({ x: 545, y: 220 + 40 * (1 - u), width: 30, height: 60 * u, fill: "#22c55e", opacity: 0.7 });
      ctx.rect({ x: 645, y: 220 + 40 * (1 - u), width: 30, height: 60 * u, fill: "#22c55e", opacity: 0.7 });
    } else if (mode === "acupotomy_micro_release") {
      // 小針刀微創鬆解：微針刀縱向精準疏通剝離纖維沾黏，張力釋放經絡通達
      ctx.line({ x1: 530, y1: 170, x2: 690, y2: 170, stroke: "#22c55e", "stroke-width": 3 });
      ctx.line({ x1: 530, y1: 310, x2: 690, y2: 310, stroke: "#22c55e", "stroke-width": 3 });
      for (let s = 0; s < 7; s++) {
        const sx = 550 + s * 20;
        ctx.line({ x1: sx, y1: 170, x2: sx, y2: 310, stroke: "#86efac", "stroke-width": 2 });
      }
      ctx.line({ x1: 610, y1: 140, x2: 610, y2: 240, stroke: "#facc15", "stroke-width": 3, "stroke-linecap": "round" });
      ctx.circle({ cx: 610, cy: 240, r: 8 * u, fill: "none", stroke: "#facc15", "stroke-width": 2 });
    }
  }

  // Phase 33 & 升級：場景 3 動態階段解說詞表（文字隨進度動態切換，杜絕無圖文變化）
  const TIMELINE_STAGE_DESC = {
    bone_healing: [
      "斷端初期纖維血腫連接，純鈦板釘剛性維持穩定",
      "骨痂雲霧狀萌發橋接，骨小樑緻密網狀交織生長",
      "骨性剛性癒合完全融合，咬合線骨質完全穩固"
    ],
    nerve_regeneration: [
      "末梢感覺神經暫時鈍化麻木，保護性低刺激照護",
      "神經軸突沿導引鞘管發芽萌生，微管向感受點伸展",
      "感覺受體完全接合傳導，神經敏銳度逐步恢復正常"
    ],
    bruise_metabolism: [
      "皮下微血管滲血與暗紫血腫聚集，局部微溫反應",
      "巨噬細胞吞噬代謝，血紅素轉化為墨綠黃褐色素",
      "色素完全代謝吸收，組織循環暢通、膚色透亮復原"
    ],
    scar_maturation: [
      "微創切口邊緣緊密對合，閉合初期局部微凸潮紅",
      "水合保濕與張力平衡，微血管消退並漸進褪紅撫平",
      "膠原排列成熟規則，淡化為細微平整之隱痕白線"
    ],
    skin_retraction: [
      "皮下微水腫與局部鬆弛，彈性加壓帶輔助貼合",
      "深層基質修復收縮，成纖維細胞拉緊組織微間隙",
      "皮下空隙完全貼合，深層輪廓平整回彈、緊緻對稱"
    ],
    dental_pulp_healing: [
      "根管清創與牙髓感染消除，封填保護牙根尖周圍組織",
      "齒槽骨基質與牙周膜漸進再生，消退局部慢性發炎反應",
      "全冠與樹脂密合固化，恢復健全咀嚼力學與防禦屏障"
    ],
    tcm_meridian_harmony: [
      "針灸得氣導引與穴位微調，驅散經絡鬱閉凝滯之氣血",
      "經脈氣血暢行全身，臟腑功能漸次調和並滋養周身筋骨",
      "陰陽氣血平衡穩固，周身經絡通達、體質精氣神充沛"
    ],
    metabolic_vessel_stabilization: [
      "代謝負荷失調初期，胰島素阻抗促使微血管承受滲透壓",
      "生活型態與醫療輔助介入，受體敏感度提升且血糖漸穩",
      "血管內皮細胞修復完整，長期維持平穩代謝降低器官負擔"
    ],
    retinal_epithelium_repair: [
      "視網膜色素上皮層微小沉積清除，黃斑部代謝壓力減輕",
      "抗氧化保護屏障重塑，感光細胞微結構功能維持穩定",
      "視網膜中心血氧灌注順暢，視覺品質與感光功能持久平穩"
    ],
    airway_mucosa_calm: [
      "急性期氣道黏膜充血水腫，溫和蒸氣與抗炎平撫患部",
      "喉頭聲門黏膜發炎消退，通氣孔徑恢復原有寬鬆截面",
      "上呼吸道黏膜上皮屏障健全，咳嗽平息呼吸自然通暢"
    ],
    pelvic_microflow_restore: [
      "骨盆深部靜脈高壓減除，異常逆流血液停止返流",
      "側支微循環網絡代償引流，會陰與下腹重墜脹感消退",
      "微血管阻抗恢復正常生理平衡，骨盆腔深層循環舒暢"
    ],
    bone_graft_integration: [
      "GTR 再生膜阻隔軟組織侵入，骨內袋填充物提供爬行支架",
      "成骨細胞移行生長，新生齒槽骨與牙周膜纖維垂直附著",
      "骨質緻密骨整合穩固，牙周囊袋深度縮減牙齒穩固健康"
    ],
    meridian_unblock_healing: [
      "小針刀精準鬆解深部經筋筋結，釋放深層神經血管卡壓",
      "穴位氣血重新灌注濡養，經絡循行通道阻滯消散",
      "經筋柔韌恢復彈性，關節活動開闔自如無疼痛障礙"
    ],
    wound_healing: [
      "術後初期加壓保護傷口，冰敷輔助抑制組織腫脹",
      "切口表皮移行對合密閉，新生肉芽組織填補癒合",
      "上皮完全角化重塑，切口平整隱痕、組織自然貼合"
    ],
    collagen_remodeling: [
      "深層能量溫熱刺激，啟動自體修復連鎖生理反應",
      "成纖維細胞大量活化，新生三股螺旋膠原交聯增生",
      "彈力纖維網格緻密交織，肌膚深層結構緊緻提拉"
    ],
    mucosal_clearance: [
      "急性發炎反應期，病原刺激黏膜引起充血水腫與不適",
      "免疫系統活化清除病原，分泌物減少且紅腫逐步消退",
      "黏膜上皮屏障修復完整，局部防禦功能恢復平穩狀態"
    ],
    homeostasis_control: [
      "生理指標波動偏離穩定區間，器官組織承受額外負荷",
      "規律生活作息與醫療調控介入，波動幅度逐步收斂平穩",
      "長期維持穩定目標區間，降低器官負擔並定期追蹤評估"
    ],
    structural_rehab: [
      "急性期組織緊繃或力學負荷失衡，應減少負重保護患部",
      "發炎反應逐步緩解，配合溫和伸展與物理照護恢復彈性",
      "強化周邊肌力分散關節負荷，維持良好姿勢預防復發"
    ],
    none: [
      "病程初期依醫師評估進行基礎照護與症狀觀察",
      "規律生活與醫療照護介入，症狀逐步趨於平穩",
      "維持良好生活型態並定期追蹤，降低復發風險"
    ],
    vessels: [
      "移植物置入初期，依賴周圍組織液維持初期滋養",
      "微血管主幹萌生並向移植物新生分支長入血管網絡",
      "血液循環網絡完整建立，細胞血氧充沛存活穩定"
    ]
  };

  // Phase 33 場景 3：五種專科生理修復歷程繪圖（大畫布立體呈現，圖文強烈呼應）
  function drawTimelineSpecialty(ctx, connector, u, unitFill) {
    if (connector === "bone_healing") {
      // 截骨剛性癒合：斷端對合 -> 骨痂雲霧橋接與骨小樑生長 -> 骨性完全癒合
      // 左側下顎骨端 (x: 90..340, y: 160..270)
      ctx.rect({ x: 90, y: 160, width: 250, height: 110, rx: 8, fill: "#334155", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.rect({ x: 90, y: 160, width: 250, height: 18, rx: 4, fill: "#e2e8f0" });
      ctx.text({ x: 215, y: 225, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "近心穩定骨端");
      // 鬆質骨網紋
      ctx.line({ x1: 140, y1: 195, x2: 290, y2: 255, stroke: "#475569", "stroke-width": 1.5, "stroke-dasharray": "4 4" });

      // 右側截骨滑移骨端 (x: 460..710, y: 160..270)
      ctx.rect({ x: 460, y: 160, width: 250, height: 110, rx: 8, fill: "#334155", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.rect({ x: 460, y: 160, width: 250, height: 18, rx: 4, fill: "#e2e8f0" });
      ctx.text({ x: 585, y: 225, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "滑移重塑骨端");
      ctx.line({ x1: 510, y1: 195, x2: 660, y2: 255, stroke: "#475569", "stroke-width": 1.5, "stroke-dasharray": "4 4" });

      // 純鈦固定接骨板 (跨接兩端)
      ctx.rect({ x: 280, y: 135, width: 240, height: 18, rx: 4, fill: "#64748b", stroke: "#cbd5e1", "stroke-width": 1.5 });
      // 4 顆純鈦螺釘固定孔 (使用 unitFill)
      const screwXs = [310, 360, 440, 490];
      for (let s = 0; s < screwXs.length; s++) {
        ctx.circle({ cx: screwXs[s], cy: 144, r: 5, fill: PALETTE[unitFill] || "#cbd5e1", stroke: "#1e293b", "stroke-width": 1.5 });
      }

      // 中央骨縫 (x: 340..460, 寬 120)
      if (u < 0.35) {
        // 階段一：初期血腫與微創固定
        ctx.rect({ x: 340, y: 160, width: 120, height: 110, rx: 6, fill: "#7f1d1d", opacity: 0.85 });
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fca5a5" }, "纖維血腫凝塊");
      } else if (u < 0.70) {
        // 階段二：骨痂雲霧生長與骨小樑交織
        const prog2 = (u - 0.35) / 0.35;
        ctx.rect({ x: 340, y: 160, width: 120, height: 110, rx: 6, fill: "#451a03", opacity: 0.6 });
        // 米黃色骨痂
        ctx.rect({ x: 350, y: 170, width: 100, height: 90, rx: 10, fill: "#fde68a", opacity: 0.5 + 0.4 * prog2 });
        // 骨小樑橋接線
        for (let i = 0; i < 7; i++) {
          const yPos = 175 + i * 12;
          ctx.line({ x1: 340, y1: yPos, x2: 460, y2: yPos + (i % 2 === 0 ? 8 : -8), stroke: "#fef3c7", "stroke-width": 2.2, opacity: prog2 });
        }
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fef08a" }, "骨痂生長橋接");
      } else {
        // 階段三：骨性完全融合
        ctx.rect({ x: 340, y: 160, width: 120, height: 110, rx: 6, fill: "#e2e8f0", opacity: 0.95 });
        ctx.rect({ x: 340, y: 160, width: 120, height: 18, rx: 4, fill: "#f1f5f9" });
        // 剛性癒合金色光芒
        ctx.circle({ cx: 400, cy: 215, r: 60, fill: "none", stroke: "#facc15", "stroke-width": 3, opacity: 0.85 });
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#1e293b" }, "骨性融合完成");
      }
    } else if (connector === "bruise_metabolism") {
      // 退瘀色譜：暗紫血腫 -> 墨綠青色膽綠素 -> 橙黃褐色膽紅素 -> 色素消散恢復膚色
      ctx.rect({ x: 90, y: 140, width: 620, height: 26, rx: 6, fill: "#fed7aa", opacity: 0.9 });
      ctx.text({ x: 150, y: 158, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#7c2d12" }, "表皮層");
      ctx.rect({ x: 90, y: 170, width: 620, height: 140, rx: 10, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.text({ x: 150, y: 196, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#64748b" }, "真皮微血管層");

      if (u < 0.35) {
        // 階段一：暗紫血腫塊
        ctx.circle({ cx: 400, cy: 240, r: 68, fill: "#4c1d95", opacity: 0.85 });
        ctx.circle({ cx: 400, cy: 240, r: 90, fill: "#701a75", opacity: 0.35 });
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#f3e8ff" }, "深層暗紫血腫");
      } else if (u < 0.70) {
        // 階段二：墨綠青色 -> 橙黃褐色轉化
        const p2 = (u - 0.35) / 0.35;
        const col = p2 < 0.5 ? "#15803d" : "#b45309";
        const txt = p2 < 0.5 ? "膽綠素代謝 (青綠色)" : "膽紅素轉化 (黃褐色)";
        ctx.circle({ cx: 400, cy: 240, r: 52 - 12 * p2, fill: col, opacity: 0.75 });
        ctx.circle({ cx: 400, cy: 240, r: 75 - 15 * p2, fill: col, opacity: 0.3 });
        // 巨噬細胞吞噬顆粒
        for (let k = 0; k < 6; k++) {
          const ang = k * Math.PI / 3;
          const kx = 400 + Math.cos(ang) * (42 * (1 - p2 * 0.4));
          const ky = 240 + Math.sin(ang) * (42 * (1 - p2 * 0.4));
          ctx.circle({ cx: kx, cy: ky, r: 4, fill: PALETTE[unitFill] || "#fef08a", opacity: 0.8 });
        }
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fef3c7" }, txt);
      } else {
        // 階段三：完全消退，自然透亮
        const p3 = (u - 0.70) / 0.30;
        ctx.circle({ cx: 400, cy: 240, r: 35, fill: "#fef08a", opacity: 0.15 * (1 - p3) });
        // 健康潤白光環
        ctx.circle({ cx: 400, cy: 240, r: 55, fill: "none", stroke: "#fde68a", "stroke-width": 2.5, opacity: 0.75 });
        ctx.circle({ cx: 400, cy: 240, r: 75, fill: "none", stroke: "#67e8f9", "stroke-width": 1.5, opacity: 0.6 });
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "膚色透亮復原");
      }
    } else if (connector === "scar_maturation") {
      // 疤痕隱痕歷程：初期微凸潮紅 -> 矽膠加壓漸進褪紅 -> 平整隱痕白線
      ctx.rect({ x: 90, y: 145, width: 620, height: 165, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      // 左右兩側正常表皮
      ctx.rect({ x: 90, y: 145, width: 230, height: 28, rx: 6, fill: "#fed7aa", opacity: 0.85 });
      ctx.text({ x: 190, y: 164, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#7c2d12" }, "正常皮膚");
      ctx.rect({ x: 480, y: 145, width: 230, height: 28, rx: 6, fill: "#fed7aa", opacity: 0.85 });
      ctx.text({ x: 610, y: 164, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#7c2d12" }, "正常皮膚");

      if (u < 0.35) {
        // 階段一：切口微凸潮紅 + 縫線對合
        ctx.rect({ x: 320, y: 145, width: 160, height: 28, rx: 6, fill: "#ef4444", opacity: 0.85 });
        ctx.line({ x1: 320, y1: 159, x2: 480, y2: 159, stroke: "#dc2626", "stroke-width": 5 });
        // 對合縫合線與節點
        for (let s = 0; s < 4; s++) {
          const sx = 340 + s * 33;
          ctx.line({ x1: sx, y1: 148, x2: sx, y2: 170, stroke: "#38bdf8", "stroke-width": 2 });
          ctx.circle({ cx: sx, cy: 159, r: 3, fill: PALETTE[unitFill] || "#38bdf8" });
        }
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fca5a5" }, "切口微凸潮紅對合");
      } else if (u < 0.70) {
        // 階段二：水合保濕加壓，漸進褪紅
        const p2 = (u - 0.35) / 0.35;
        // 矽膠加壓保護層
        ctx.rect({ x: 300, y: 135, width: 200, height: 48, rx: 8, fill: "#7dd3fc", opacity: 0.35 });
        ctx.line({ x1: 320, y1: 159, x2: 480, y2: 159, stroke: "#f472b6", "stroke-width": 3.5 - 1.5 * p2 });
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fbcfe8" }, "水合加壓漸進褪紅");
      } else {
        // 階段三：平整隱痕細白線
        ctx.rect({ x: 320, y: 145, width: 160, height: 28, rx: 6, fill: "#fed7aa", opacity: 0.85 });
        ctx.line({ x1: 320, y1: 159, x2: 480, y2: 159, stroke: "#f8fafc", "stroke-width": 1.2, "stroke-dasharray": "2 1" });
        // 金色隱痕修復光環
        ctx.circle({ cx: 400, cy: 159, r: 28, fill: "none", stroke: "#facc15", "stroke-width": 2, opacity: 0.8 });
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "膠原重整平整隱痕");
      }
    } else if (connector === "nerve_regeneration") {
      // 感覺神經重生：暫時麻木遲滯 -> 軸突萌發延伸 -> 感覺受體完全接合傳導
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      // 左側神經幹
      ctx.line({ x1: 120, y1: 225, x2: 240, y2: 225, stroke: "#eab308", "stroke-width": 7, "stroke-linecap": "round" });
      ctx.circle({ cx: 120, cy: 225, r: 8, fill: "#ca8a04" });
      ctx.rect({ x: 132, y: 240, width: 96, height: 20, rx: 4, fill: "#0f172a", opacity: 0.9 });
      ctx.text({ x: 180, y: 254, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fde047" }, "感覺神經主幹");

      // 右側 4 個感覺感受小體
      const receptorYs = [170, 205, 245, 280];
      for (let r = 0; r < receptorYs.length; r++) {
        const ry = receptorYs[r];
        const isConnected = u >= 0.70;
        ctx.circle({ cx: 640, cy: ry, r: 8, fill: isConnected ? (PALETTE[unitFill] || "#facc15") : "#475569", stroke: "#ffffff", "stroke-width": 1.5 });
      }

      if (u < 0.35) {
        // 階段一：神經鈍化與麻木同心光圈
        ctx.circle({ cx: 240, cy: 225, r: 24, fill: "none", stroke: "#64748b", "stroke-width": 2, "stroke-dasharray": "4 4" });
        ctx.circle({ cx: 240, cy: 225, r: 42, fill: "none", stroke: "#64748b", "stroke-width": 1.5, "stroke-dasharray": "6 6" });
        ctx.text({ x: 420, y: 230, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "神經暫時鈍化 (局部麻木)");
      } else if (u < 0.70) {
        // 階段二：鮮黃軸突發芽生長
        const p2 = (u - 0.35) / 0.35;
        const curX = 240 + (640 - 240) * p2;
        for (let r = 0; r < receptorYs.length; r++) {
          const ry = receptorYs[r];
          const midY = (225 + ry) / 2;
          ctx.path({ d: "M 240 225 Q " + (240 + (curX - 240) * 0.5) + " " + midY + " " + curX + " " + (225 + (ry - 225) * p2), fill: "none", stroke: "#facc15", "stroke-width": 2.5, "stroke-linecap": "round" });
          ctx.circle({ cx: curX, cy: 225 + (ry - 225) * p2, r: 3.5, fill: "#fef08a" });
        }
        ctx.text({ x: 420, y: 230, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fef08a" }, "神經軸突萌芽延伸生長");
      } else {
        // 階段三：完全接合，電位傳導脈衝流動
        for (let r = 0; r < receptorYs.length; r++) {
          const ry = receptorYs[r];
          const midY = (225 + ry) / 2;
          ctx.path({ d: "M 240 225 Q 440 " + midY + " 640 " + ry, fill: "none", stroke: "#facc15", "stroke-width": 2.5, "stroke-linecap": "round" });
          // 電位脈衝光點
          const pulseX = 240 + 380 * ((u * 4 + r * 0.25) % 1);
          ctx.circle({ cx: pulseX, cy: midY, r: 4, fill: "#38bdf8" });
        }
        ctx.text({ x: 420, y: 230, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "感覺受體接通 傳導敏銳復原");
      }
    } else if (connector === "skin_retraction") {
      // 組織緊緻回縮：水腫下垂鬆弛 -> 纖維網格收縮拉提 -> 緊緻平整回彈
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      // 深層筋膜基底
      ctx.rect({ x: 120, y: 280, width: 560, height: 16, rx: 4, fill: "#334155" });
      ctx.text({ x: 400, y: 293, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#64748b" }, "深層筋膜骨架固定層");

      if (u < 0.35) {
        // 階段一：下垂波浪線與水腫層
        let d = "M 120 180";
        for (let i = 1; i <= 14; i++) {
          const x = 120 + i * 40;
          const y = 180 + 24 * Math.sin(i * 0.9);
          d += " L " + x + " " + y.toFixed(1);
        }
        ctx.path({ d: d, fill: "none", stroke: "#f9a8d4", "stroke-width": 4 });
        // 水腫液層
        ctx.rect({ x: 140, y: 215, width: 520, height: 50, rx: 8, fill: "#0284c7", opacity: 0.35 });
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#7dd3fc" }, "皮下微水腫與局部鬆弛");
      } else if (u < 0.70) {
        // 階段二：纖維隔膜收縮，向上拉提
        const p2 = (u - 0.35) / 0.35;
        let d = "M 120 180";
        for (let i = 1; i <= 14; i++) {
          const x = 120 + i * 40;
          const y = 180 + (24 - 16 * p2) * Math.sin(i * 0.9);
          d += " L " + x + " " + y.toFixed(1);
        }
        ctx.path({ d: d, fill: "none", stroke: "#f472b6", "stroke-width": 3.5 });
        // 向上收縮拉力箭頭
        for (let k = 0; k < 5; k++) {
          const kx = 180 + k * 110;
          ctx.line({ x1: kx, y1: 270, x2: kx, y2: 210, stroke: "#fbbf24", "stroke-width": 2 });
          ctx.line({ x1: kx - 5, y1: 220, x2: kx, y2: 210, stroke: "#fbbf24", "stroke-width": 2 });
          ctx.line({ x1: kx + 5, y1: 220, x2: kx, y2: 210, stroke: "#fbbf24", "stroke-width": 2 });
        }
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fde047" }, "深層基質修復 垂直纖維收縮拉提");
      } else {
        // 階段三：平整緊緻，輪廓回彈
        ctx.line({ x1: 120, y1: 180, x2: 680, y2: 180, stroke: "#ec4899", "stroke-width": 3.5 });
        // 緊緻金色光弧
        ctx.circle({ cx: 400, cy: 180, r: 40, fill: "none", stroke: "#facc15", "stroke-width": 2.5, opacity: 0.85 });
        ctx.text({ x: 400, y: 240, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "皮下空隙緊密貼合 輪廓平整回彈");
      }
    } else if (connector === "dental_pulp_healing") {
      // 牙科修復歷程：牙髓腔清創保護 -> 根尖與牙周再生 -> 全冠密封咀嚼穩定
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.rect({ x: 120, y: 260, width: 560, height: 35, rx: 6, fill: "#334155" });
      ctx.text({ x: 400, y: 282, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#94a3b8" }, "健康齒槽骨與牙周組織基底");

      if (u < 0.35) {
        // 階段一：根管清創與暫時封填
        ctx.path({ d: "M 360 160 L 440 160 L 420 250 L 380 250 Z", fill: "#0f172a", stroke: "#94a3b8", "stroke-width": 2 });
        ctx.rect({ x: 385, y: 180, width: 30, height: 60, rx: 4, fill: "#f59e0b", opacity: 0.8 });
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fde68a" }, "根管感染清除 暫封藥物觀察");
      } else if (u < 0.70) {
        // 階段二：根尖骨質沉積與牙周膜修復
        ctx.path({ d: "M 360 160 L 440 160 L 420 250 L 380 250 Z", fill: "#1e293b", stroke: "#38bdf8", "stroke-width": 2 });
        ctx.rect({ x: 385, y: 175, width: 30, height: 75, rx: 4, fill: "#0284c7", opacity: 0.85 });
        ctx.circle({ cx: 400, cy: 255, r: 16, fill: "none", stroke: "#4ade80", "stroke-width": 2, "stroke-dasharray": "3 3" });
        ctx.text({ x: 400, y: 220, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#67e8f9" }, "緻密充填完成 根尖周圍基質再生");
      } else {
        // 階段三：全冠修復，齒列咬合屏障完整
        ctx.path({ d: "M 340 155 C 360 145 440 145 460 155 L 435 250 L 365 250 Z", fill: "#f8fafc", stroke: "#38bdf8", "stroke-width": 2.5 });
        ctx.circle({ cx: 400, cy: 195, r: 24, fill: "none", stroke: "#22c55e", "stroke-width": 2, opacity: 0.9 });
        ctx.text({ x: 400, y: 225, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "全冠密合防護 健全咀嚼力學重建");
      }
    } else if (connector === "tcm_meridian_harmony") {
      // 中醫經絡調和：氣滯驅散 -> 經絡流注 -> 陰陽調和
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.line({ x1: 140, y1: 225, x2: 660, y2: 225, stroke: "#334155", "stroke-width": 6 });

      if (u < 0.35) {
        // 階段一：針刺穴位，鬱閉氣血鬆解
        ctx.circle({ cx: 400, cy: 225, r: 24, fill: "#7f1d1d", opacity: 0.75 });
        ctx.line({ x1: 340, y1: 160, x2: 395, y2: 220, stroke: "#facc15", "stroke-width": 3, "stroke-linecap": "round" });
        ctx.text({ x: 400, y: 260, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fca5a5" }, "針灸入穴得氣 局部鬱滯漸進鬆解");
      } else if (u < 0.70) {
        // 階段二：經氣流注傳導，雙向暢通
        ctx.line({ x1: 140, y1: 225, x2: 660, y2: 225, stroke: "#38bdf8", "stroke-width": 5, opacity: 0.85 });
        for (let p = 0; p < 5; p++) {
          const px = 200 + p * 100;
          ctx.circle({ cx: px, cy: 225, r: 6, fill: "#fde047" });
        }
        ctx.text({ x: 400, y: 260, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#7dd3fc" }, "經脈波紋傳導 氣血通暢循行全身");
      } else {
        // 階段三：陰陽平秘，臟腑精氣充沛
        ctx.line({ x1: 140, y1: 225, x2: 660, y2: 225, stroke: "#22c55e", "stroke-width": 5 });
        ctx.circle({ cx: 400, cy: 225, r: 35, fill: "none", stroke: "#facc15", "stroke-width": 2.5, opacity: 0.9 });
        ctx.text({ x: 400, y: 260, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "臟腑氣血安和 陰陽平衡體質穩固");
      }
    } else if (connector === "metabolic_vessel_stabilization") {
      // 內分泌代謝穩定：血管基底減壓 -> 受體敏感回復 -> 內皮細胞代謝平衡
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.rect({ x: 120, y: 170, width: 560, height: 18, rx: 4, fill: "#475569" });
      ctx.rect({ x: 120, y: 260, width: 560, height: 18, rx: 4, fill: "#475569" });

      if (u < 0.35) {
        // 階段一：血管受糖毒壓迫與微循環減壓
        ctx.rect({ x: 140, y: 195, width: 520, height: 60, rx: 6, fill: "#78350f", opacity: 0.45 });
        ctx.text({ x: 400, y: 232, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fde68a" }, "調整生活作息 減輕微血管代謝負荷");
      } else if (u < 0.70) {
        // 階段二：受體敏感化，細胞攝入葡萄糖
        ctx.rect({ x: 140, y: 195, width: 520, height: 60, rx: 6, fill: "#065f46", opacity: 0.45 });
        for (let g = 0; g < 6; g++) {
          const gx = 200 + g * 80;
          ctx.circle({ cx: gx, cy: 225, r: 5, fill: "#34d399" });
        }
        ctx.text({ x: 400, y: 232, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#6ee7b7" }, "受體靈敏活化 葡萄糖順暢代謝入細胞");
      } else {
        // 階段三：內皮修復完整，長期維持平穩
        ctx.rect({ x: 120, y: 170, width: 560, height: 18, rx: 4, fill: "#10b981", opacity: 0.8 });
        ctx.rect({ x: 120, y: 260, width: 560, height: 18, rx: 4, fill: "#10b981", opacity: 0.8 });
        ctx.circle({ cx: 400, cy: 225, r: 25, fill: "none", stroke: "#38bdf8", "stroke-width": 2 });
        ctx.text({ x: 400, y: 232, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "血管內皮完整修復 長期穩定代謝目標");
      }
    } else if (connector === "retinal_epithelium_repair") {
      // 視網膜色素上皮修復歷程
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.path({ d: "M 120 180 Q 400 300 680 180", fill: "none", stroke: "#eab308", "stroke-width": 5 });
      if (u < 0.35) {
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fde68a" }, "清除感光代謝微沉積 減輕黃斑部負荷");
      } else if (u < 0.70) {
        ctx.path({ d: "M 120 180 Q 400 300 680 180", fill: "none", stroke: "#38bdf8", "stroke-width": 3, opacity: 0.8 });
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#67e8f9" }, "色素上皮屏障重塑 感光微結構功能穩定");
      } else {
        ctx.circle({ cx: 400, cy: 235, r: 30, fill: "none", stroke: "#22c55e", "stroke-width": 2.5, opacity: 0.9 });
        ctx.text({ x: 400, y: 245, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "視網膜微血流順暢 感光功能長效平穩");
      }
    } else if (connector === "airway_mucosa_calm") {
      // 氣道黏膜消腫歷程
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      const lumenR = 15 + 40 * u;
      ctx.ellipse({ cx: 400, cy: 225, rx: lumenR, ry: lumenR * 0.7, fill: "#0f172a", stroke: "#38bdf8", "stroke-width": 3 });
      if (u < 0.35) {
        ctx.text({ x: 400, y: 230, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fca5a5" }, "急性充血水腫 局部保濕抑制發炎");
      } else if (u < 0.70) {
        ctx.text({ x: 400, y: 230, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#7dd3fc" }, "喉頭腫脹退散 通氣截面漸進展開");
      } else {
        ctx.text({ x: 400, y: 230, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, "黏膜屏障健全復原 呼吸寬鬆通暢");
      }
    } else if (connector === "pelvic_microflow_restore") {
      // 骨盆微循環回流恢復
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      for (let i = 0; i < 5; i++) {
        const x = 200 + i * 100;
        ctx.line({ x1: x, y1: 170, x2: x, y2: 280, stroke: "#3b82f6", "stroke-width": 3 + 2 * (1 - u), "stroke-dasharray": u > 0.5 ? "4 4" : "" });
      }
      ctx.text({ x: 400, y: 230, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: u > 0.7 ? "#ffffff" : "#93c5fd" }, u > 0.7 ? "靜脈回流暢通 骨盆腔深層循環舒暢" : "微血管阻抗恢復正常 異常返流停止");
    } else if (connector === "bone_graft_integration") {
      // 牙周骨整合修復
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.rect({ x: 370, y: 160, width: 60, height: 130, rx: 4, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
      ctx.rect({ x: 310, y: 200 + 40 * (1 - u), width: 50, height: 80 * u, fill: "#22c55e", opacity: 0.75 });
      ctx.rect({ x: 440, y: 200 + 40 * (1 - u), width: 50, height: 80 * u, fill: "#22c55e", opacity: 0.75 });
      ctx.text({ x: 400, y: 230, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#ffffff" }, u > 0.7 ? "齒槽骨緻密再生 牙齒穩固健康" : "成骨細胞攀爬生長 新生牙周骨整合");
    } else if (connector === "meridian_unblock_healing") {
      // 經絡疏通濡養
      ctx.rect({ x: 90, y: 140, width: 620, height: 170, rx: 12, fill: "#1e293b", stroke: "#334155", "stroke-width": 1.5 });
      ctx.path({ d: "M 150 225 Q 400 " + (225 - 40 * Math.sin(u * Math.PI)) + " 650 225", fill: "none", stroke: "#facc15", "stroke-width": 4 });
      ctx.circle({ cx: 400, cy: 225, r: 25 * u, fill: "none", stroke: "#22c55e", "stroke-width": 2 });
      ctx.text({ x: 400, y: 270, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#ffffff" }, u > 0.7 ? "經筋柔韌恢復彈性 氣血通達無痛" : "微創針刀鬆解卡壓 經穴氣血充盈濡養");
    }
  }

  // Phase 49-02：Scene 2 治療方式差異性結果 — 四種臨床範式分流
  const CONTRAST_FORK_MODES = [
    "mucosal_irritant_surge", "metabolic_mechanical_overload", "metabolic_insulin_resistance",
    "vitreous_drusen_degeneration", "tcm_qi_stagnation", "airway_laryngeal_edema", "venous_plexus_reflux"
  ];
  const CONTRAST_MATRIX_MODES = [
    "tissue_trauma_torn_vessel", "scar_contracture_ectropion",
    "silicone_extrusion_erythema", "capsular_contracture_ball", "periodontal_bone_defect", "tcm_deep_adhesion"
  ];
  const CONTRAST_SCAN_MODES = [
    "scattered", "thermal_spread", "nodule_clumping", "dental_caries_erosion"
  ];

  function resolveContrastLayout(params) {
    const layout = params && params.contrast_layout;
    if (layout === "side_by_side" || layout === "outcome_fork" || layout === "tradeoff_matrix" || layout === "layered_scan") {
      return layout;
    }
    const leftMode = params && params.left ? params.left.mode : "";
    if (CONTRAST_FORK_MODES.indexOf(leftMode) >= 0) return "outcome_fork";
    if (CONTRAST_MATRIX_MODES.indexOf(leftMode) >= 0) return "tradeoff_matrix";
    if (CONTRAST_SCAN_MODES.indexOf(leftMode) >= 0) return "layered_scan";
    return "side_by_side";
  }

  function drawContrastOutcomeFork(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【處置路徑與病程分叉演進】");
    ctx.text({ x: 750, y: 56, "text-anchor": "end", "font-size": 11, fill: "#64748b" }, "不同介入方式之長期結果差異");

    // 起點臨床基準節點
    const pulse = ctx.motion ? ctx.motion.breathing(u, 2.0, 0.08) : 1.0;
    ctx.circle({ cx: 112, cy: 240, r: 34 * pulse, fill: "#1e3a5f", stroke: "#38bdf8", "stroke-width": 2 });
    ctx.text({ x: 112, y: 236, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#e0f2fe" }, "目前病灶");
    ctx.text({ x: 112, y: 253, "text-anchor": "middle", "font-size": 11, fill: "#93c5fd" }, "介入決策點");

    const pathU = ctx.motion ? ctx.motion.easeOutCubic(clampNumber(u / 0.78, 0, 1)) : clampNumber(u / 0.78, 0, 1);

    // 上方路徑（對照／保守或單一處置）：虛線緩坡起伏
    ctx.path({
      d: "M 146 232 C 250 220, 320 148, 465 148",
      fill: "none",
      stroke: "#f59e0b",
      "stroke-width": 3,
      "stroke-dasharray": "6 5",
      pathLength: "100",
      "stroke-dashoffset": String((100 * (1 - pathU)).toFixed(2))
    });
    // 下方路徑（推薦／精準處置）：實線平穩下降或穩定回正
    ctx.path({
      d: "M 146 248 C 250 260, 320 332, 465 332",
      fill: "none",
      stroke: "#10b981",
      "stroke-width": 4,
      "stroke-linecap": "round",
      pathLength: "100",
      "stroke-dashoffset": String((100 * (1 - pathU)).toFixed(2))
    });

    // 路徑追蹤光點
    const dotX = 146 + (465 - 146) * pathU;
    const topDotY = 232 - 84 * Math.sin(pathU * Math.PI * 0.5);
    const botDotY = 248 + 84 * Math.sin(pathU * Math.PI * 0.5);
    ctx.circle({ cx: dotX, cy: topDotY, r: 5, fill: "#fbbf24" });
    ctx.circle({ cx: dotX, cy: botDotY, r: 6, fill: "#6ee7b7" });

    // 右側結果卡（隨路徑抵達淡入）
    const cardAlpha = clampNumber((u - 0.25) / 0.35, 0.25, 1);
    ctx.rect({ x: 472, y: 92, width: 278, height: 122, rx: 12, fill: "#273549", stroke: "#f59e0b", "stroke-width": 1.5, opacity: cardAlpha });
    ctx.text({ x: 492, y: 122, "font-size": 16, "font-weight": "bold", fill: "#fbbf24", opacity: cardAlpha }, params.left.title);
    ctx.text({ x: 492, y: 146, "font-size": 12, fill: "#cbd5e1", opacity: cardAlpha }, params.left.note);
    ctx.text({ x: 492, y: 194, "font-size": 12, "font-weight": "bold", fill: "#fcd34d", opacity: cardAlpha }, params.left.footnote);

    ctx.rect({ x: 472, y: 266, width: 278, height: 128, rx: 12, fill: "#1e3a2f", stroke: "#10b981", "stroke-width": 2, opacity: cardAlpha });
    ctx.text({ x: 492, y: 296, "font-size": 16, "font-weight": "bold", fill: "#6ee7b7", opacity: cardAlpha }, params.right.title);
    ctx.text({ x: 492, y: 320, "font-size": 12, fill: "#e2e8f0", opacity: cardAlpha }, params.right.note);
    ctx.text({ x: 492, y: 372, "font-size": 12, "font-weight": "bold", fill: "#a7f3d0", opacity: cardAlpha }, params.right.footnote);
  }

  function drawContrastTradeoffMatrix(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【治療方式臨床權衡指標比較】");
    ctx.text({ x: 750, y: 56, "text-anchor": "end", "font-size": 11, fill: "#64748b" }, "客觀比較組織影響與恢復特徵");

    // 頂部兩側方案標頭卡
    ctx.rect({ x: 50, y: 74, width: 330, height: 64, rx: 10, fill: "#273549", stroke: "#f59e0b", "stroke-width": 1.5 });
    ctx.text({ x: 215, y: 100, "text-anchor": "middle", "font-size": 16, "font-weight": "bold", fill: "#fbbf24" }, params.left.title);
    ctx.text({ x: 215, y: 122, "text-anchor": "middle", "font-size": 12, fill: "#cbd5e1" }, params.left.note);

    ctx.rect({ x: 420, y: 74, width: 330, height: 64, rx: 10, fill: "#1e3a2f", stroke: "#10b981", "stroke-width": 2 });
    ctx.text({ x: 585, y: 100, "text-anchor": "middle", "font-size": 16, "font-weight": "bold", fill: "#6ee7b7" }, params.right.title);
    ctx.text({ x: 585, y: 122, "text-anchor": "middle", "font-size": 12, fill: "#e2e8f0" }, params.right.note);

    const barU = clampNumber(u / 0.7, 0, 1);
    const metrics = [
      { label: "組織影響範圍", leftW: 0.78, rightW: 0.28, leftText: "影響範圍較廣", rightText: "精準鎖定目標" },
      { label: "術後恢復負荷", leftW: 0.74, rightW: 0.30, leftText: "腫脹與恢復期較長", rightText: "日常作息影響較小" },
      { label: "周邊結構保留", leftW: 0.38, rightW: 0.88, leftText: "鄰近組織承受張力", rightText: "保留健康神經血管" }
    ];

    for (let i = 0; i < metrics.length; i++) {
      const m = metrics[i];
      const ry = 158 + i * 74;
      ctx.rect({ x: 50, y: ry, width: 700, height: 60, rx: 10, fill: "#0f172a", stroke: "#334155" });
      ctx.text({ x: 400, y: ry + 20, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#94a3b8" }, m.label);

      // 左側量條（由中線向左延伸）
      const lw = 240 * m.leftW * barU;
      ctx.rect({ x: 375 - lw, y: ry + 32, width: lw, height: 14, rx: 7, fill: "#f59e0b", opacity: 0.85 });
      ctx.text({ x: 66, y: ry + 43, "font-size": 11, fill: "#fcd34d" }, m.leftText);

      // 右側量條（由中線向右延伸）
      const rw = 240 * m.rightW * barU;
      ctx.rect({ x: 425, y: ry + 32, width: rw, height: 14, rx: 7, fill: "#10b981", opacity: 0.9 });
      ctx.text({ x: 734, y: ry + 43, "text-anchor": "end", "font-size": 11, fill: "#6ee7b7" }, m.rightText);
    }

    ctx.text({ x: 215, y: 402, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fbbf24" }, params.left.footnote);
    ctx.text({ x: 585, y: 402, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#6ee7b7" }, params.right.footnote);
  }

  function drawContrastLayeredScan(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【同解剖組織分層掃描對比】");

    // 上方標題
    ctx.text({ x: 220, y: 84, "text-anchor": "middle", "font-size": 17, "font-weight": "bold", fill: "#fbbf24" }, params.left.title);
    ctx.text({ x: 220, y: 104, "text-anchor": "middle", "font-size": 12, fill: "#94a3b8" }, params.left.note);
    ctx.text({ x: 580, y: 84, "text-anchor": "middle", "font-size": 17, "font-weight": "bold", fill: "#6ee7b7" }, params.right.title);
    ctx.text({ x: 580, y: 104, "text-anchor": "middle", "font-size": 12, fill: "#94a3b8" }, params.right.note);

    // 統一組織切面底圖（表層→中層→深層）
    ctx.rect({ x: 64, y: 122, width: 672, height: 246, rx: 12, fill: "#273549", stroke: "#475569", "stroke-width": 1.5 });
    ctx.rect({ x: 64, y: 122, width: 672, height: 48, rx: 8, fill: PALETTE.skin, opacity: 0.25 });
    ctx.rect({ x: 64, y: 170, width: 672, height: 112, fill: PALETTE.pale, opacity: 0.14 });
    ctx.rect({ x: 64, y: 282, width: 672, height: 86, rx: 8, fill: "#1e3a5f", opacity: 0.45 });

    // 左半部組織呈現（擴散／不均勻團塊）
    const leftFill = PALETTE[params.left.unit_fill] || PALETTE.warn;
    for (let k = 0; k < 5; k++) {
      const cx = 135 + deterministicHash(k, 5) * 185;
      const cy = 188 + deterministicHash(k, 9) * 115;
      const rad = 16 + 10 * Math.sin(u * Math.PI * 3 + k);
      ctx.circle({ cx: cx, cy: cy, r: clampNumber(rad, 10, 30), fill: leftFill, opacity: 0.55 });
    }
    ctx.circle({ cx: 230, cy: 230, r: 44 + 14 * Math.sin(u * Math.PI * 2), fill: "none", stroke: "#f59e0b", "stroke-width": 2, "stroke-dasharray": "5 4", opacity: 0.7 });

    // 右半部組織呈現（均勻分層／精準鎖定深層）
    const rightFill = PALETTE[params.right.unit_fill] || PALETTE.ok;
    for (let r = 0; r < 2; r++) {
      const ry = 204 + r * 48;
      ctx.line({ x1: 430, y1: ry, x2: 705, y2: ry, stroke: "#38bdf8", "stroke-width": 1.5, "stroke-dasharray": "4 4", opacity: 0.5 });
      for (let c = 0; c < 5; c++) {
        const ux = 460 + c * 52;
        const popU = clampNumber((u - (r * 5 + c) * 0.05) / 0.15, 0, 1);
        ctx.circle({ cx: ux, cy: ry, r: 9 * popU, fill: rightFill, stroke: "#6ee7b7", "stroke-width": 1.5, opacity: 0.9 });
      }
    }

    // 動態掃描分界線（左右輕微掃動後停於中線，突顯對比）
    const scanX = 400 + Math.sin(Math.min(1, u * 1.4) * Math.PI) * 55;
    ctx.line({ x1: scanX, y1: 116, x2: scanX, y2: 374, stroke: "#38bdf8", "stroke-width": 2.5 });
    ctx.circle({ cx: scanX, cy: 245, r: 14, fill: "#0f172a", stroke: "#38bdf8", "stroke-width": 2 });
    ctx.text({ x: scanX, y: 249, "text-anchor": "middle", "font-size": 10, "font-weight": "bold", fill: "#e0f2fe" }, "對比");

    ctx.text({ x: 220, y: 398, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fbbf24" }, params.left.footnote);
    ctx.text({ x: 580, y: 398, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#6ee7b7" }, params.right.footnote);
  }

  function drawContrast(ctx, params, u) {
    const layout = resolveContrastLayout(params);
    if (layout === "outcome_fork") {
      drawContrastOutcomeFork(ctx, params, u);
      return;
    }
    if (layout === "tradeoff_matrix") {
      drawContrastTradeoffMatrix(ctx, params, u);
      return;
    }
    if (layout === "layered_scan") {
      drawContrastLayeredScan(ctx, params, u);
      return;
    }

    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    // 中線能量流動虛線與 VS 亮點標記
    const dashShift = (u * 40) % 12;
    ctx.line({ x1: 400, y1: 50, x2: 400, y2: 430, stroke: "#475569", "stroke-width": 2, "stroke-dasharray": "6 6", "stroke-dashoffset": String(dashShift) });
    if (u >= 0.35) {
      const vsPulse = ctx.motion ? ctx.motion.breathing(u, 3, 0.15) : 1.0;
      ctx.circle({ cx: 400, cy: 240, r: 16 * vsPulse, fill: "#0f172a", stroke: "#fbbf24", "stroke-width": 1.5 });
      ctx.text({ x: 400, y: 244, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fbbf24" }, "VS");
    }

    // 左側面板（對照側：客觀呼吸微脈動取代過度驚悚震顫）
    const tremorX = Math.sin(u * Math.PI * 6) * 0.4;
    const tremorY = Math.cos(u * Math.PI * 6) * 0.3;
    ctx.text({ x: 210, y: 65, "text-anchor": "middle", "font-size": 18, "font-weight": "bold", fill: PALETTE.warn }, params.left.title);
    ctx.text({ x: 210, y: 92, "text-anchor": "middle", "font-size": 13, fill: "#94a3b8" }, params.left.note);
    ctx.rect({ x: 50 + tremorX, y: 115 + tremorY, width: 320, height: 250, rx: 12, fill: "#273549", stroke: "#ef4444", "stroke-width": 1.5 });

    const leftFill = PALETTE[params.left.unit_fill] || PALETTE.fat;
    const leftStroke = strokeFor(params.left.unit_fill);
    const rightFill = PALETTE[params.right.unit_fill] || PALETTE.fat;
    const rightStroke = strokeFor(params.right.unit_fill);

    if (params.left.mode === "mass") {
      const growScale = Math.min(1, u * 2);
      const rad = 56 * growScale;
      ctx.circle({ cx: 210, cy: 235, r: rad, fill: leftFill, stroke: leftStroke, "stroke-width": 2 });
      if (params.left.core_effect === "dim" && u >= 0.38) {
        const coreU = Math.min(1, (u - 0.38) / 0.35);
        const pulse = 0.75 + 0.25 * Math.sin(u * Math.PI * 6);
        ctx.circle({ cx: 210, cy: 235, r: 38 * coreU, fill: "#451a03", opacity: 0.85 * pulse });
        if (coreU > 0.6) {
          ctx.text({ x: 210, y: 240, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#ffffff" }, params.left.core_label);
        }
      }
    } else if (params.left.mode === "wide_incision") {
      // 寬切口：切口隨進度張開、皮瓣牽開，神經附近以紅色光暈標示壓迫風險（對照組警示）
      const openU = Math.min(1, u * 2);
      const gap = 6 + 22 * openU;
      ctx.rect({ x: 110, y: 230 - gap / 2, width: 200, height: gap, rx: 6, fill: "#7f1d1d", opacity: 0.85 });
      ctx.line({ x1: 110, y1: 230 - gap / 2, x2: 92, y2: 218 - gap / 2, stroke: "#94a3b8", "stroke-width": 2.5, "stroke-linecap": "round" });
      ctx.line({ x1: 110, y1: 230 + gap / 2, x2: 92, y2: 242 + gap / 2, stroke: "#94a3b8", "stroke-width": 2.5, "stroke-linecap": "round" });
      ctx.line({ x1: 310, y1: 230 - gap / 2, x2: 328, y2: 218 - gap / 2, stroke: "#94a3b8", "stroke-width": 2.5, "stroke-linecap": "round" });
      ctx.line({ x1: 310, y1: 230 + gap / 2, x2: 328, y2: 242 + gap / 2, stroke: "#94a3b8", "stroke-width": 2.5, "stroke-linecap": "round" });
      if (u >= 0.4) {
        const pressU = Math.min(1, (u - 0.4) / 0.4);
        const pulse = 0.8 + 0.2 * Math.sin(u * Math.PI * 6);
        ctx.circle({ cx: 210, cy: 300, r: (14 + 10 * pulse) * pressU, fill: "#ef4444", opacity: 0.35 });
        ctx.circle({ cx: 210, cy: 300, r: 4, fill: "#fde047" });
        if (pressU > 0.6) {
          ctx.text({ x: 210, y: 326, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fca5a5" }, params.left.core_label);
        }
      }
    } else if (params.left.mode === "thermal_spread") {
      // 熱能擴散：由中心向外的同心熱暈，代表組織受熱範圍逐步擴大（對照組）
      for (let ring = 0; ring < 4; ring++) {
        const ringU = Math.max(0, Math.min(1, u * 1.6 - ring * 0.18));
        ctx.circle({ cx: 210, cy: 235, r: 18 + 68 * ringU, fill: "none", stroke: PALETTE.warn, "stroke-width": 2.5, opacity: 0.7 * (1 - ringU * 0.6) });
      }
      ctx.circle({ cx: 210, cy: 235, r: 22, fill: leftFill, stroke: leftStroke, "stroke-width": 2 });
    } else if (CONTRAST_LEFT_SPECIALTY.indexOf(params.left.mode) >= 0) {
      drawContrastLeftSpecialty(ctx, params.left.mode, u);
    } else if (CONTRAST_LEFT_BASE.indexOf(params.left.mode) >= 0) {
      drawContrastLeftBase(ctx, params.left.mode, u);
    } else {
      // scattered mode
      for (let i = 0; i < 6; i++) {
        const hx = deterministicHash(i, 3);
        const hy = deterministicHash(i, 7);
        const cx = 90 + hx * 240;
        const cy = 145 + hy * 190;
        ctx.circle({ cx: cx, cy: cy, r: 16, fill: leftFill, stroke: leftStroke, "stroke-width": 1.5 });
      }
    }
    ctx.text({ x: 210, y: 395, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: PALETTE.warn }, params.left.footnote);

    // 右側面板（推薦側：注入翡翠綠流光防護屏障與時間差順滑破局）
    const rightAppear = clampNumber((u - 0.12) / 0.28, 0, 1);
    const rightEase = ctx.motion ? ctx.motion.easeOutCubic(rightAppear) : rightAppear;
    ctx.text({ x: 590, y: 65, "text-anchor": "middle", "font-size": 18, "font-weight": "bold", fill: PALETTE.ok, opacity: 0.35 + 0.65 * rightEase }, params.right.title);
    ctx.text({ x: 590, y: 92, "text-anchor": "middle", "font-size": 13, fill: "#94a3b8", opacity: 0.35 + 0.65 * rightEase }, params.right.note);
    ctx.rect({ x: 430, y: 115, width: 320, height: 250, rx: 12, fill: "#273549", stroke: PALETTE.ok, "stroke-width": 2 });
    const shieldPulse = ctx.motion ? ctx.motion.breathing(u, 2.5, 0.15) : 1.0;
    ctx.rect({ x: 428, y: 113, width: 324, height: 254, rx: 14, fill: "none", stroke: "#6ee7b7", "stroke-width": 1.5, opacity: clampNumber(0.45 * shieldPulse * rightEase, 0.15, 0.8) });

    if (Array.isArray(params.right.points) && params.right.points.length > 0) {
      const pts = params.right.points.slice(0, 3);
      const icons = Array.isArray(params.right.icons) ? params.right.icons : [];
      const iconPath = function(name) {
        const map = {
          water_cup: "M -6 -6 L -4 7 L 4 7 L 6 -6 Z M -5 -2 L 5 -2",
          breathable_wear: "M -7 -5 L -3 -7 L 3 -7 L 7 -5 L 9 0 L 6 2 L 5 0 L 5 7 L -5 7 L -5 0 L -6 2 L -9 0 Z",
          no_scratch: "M -5 6 L -5 -3 M -2 6 L -2 -6 M 1 6 L 1 -6 M 4 6 L 4 -3 M -7 -7 L 7 7",
          wash_hands: "M -6 2 C -6 -4 0 -4 0 0 C 0 -4 6 -4 6 2 C 6 6 -6 6 -6 2 Z M -3 -6 L -3 -4 M 3 -6 L 3 -4",
          mask: "M -7 -3 L 7 -3 L 6 4 C 2 6 -2 6 -6 4 Z M -7 -1 L -9 0 M 7 -1 L 9 0",
          ointment: "M -4 -6 L 4 -6 L 5 5 L -5 5 Z M -2 -8 L 2 -8 L 2 -6 L -2 -6 Z",
          rest: "M -8 3 L 8 3 M -8 6 L -8 -2 M 8 6 L 8 0 M -6 0 L -2 0",
          diet: "M -5 -6 L -5 6 M -7 -6 L -7 -1 M -3 -6 L -3 -1 M 4 -6 L 4 6 M 4 -6 C 7 -4 7 0 4 1",
          exercise: "M 0 -6 A 2 2 0 1 1 0 -2 A 2 2 0 1 1 0 -6 M -5 1 L 0 -1 L 5 1 M -3 7 L 0 2 L 4 7",
          doctor: "M -5 -5 L -5 1 A 5 5 0 0 0 5 1 L 5 -5 M 0 6 L 0 8 M -2 -5 L 2 -5",
          thermometer: "M 0 -7 L 0 2 A 3 3 0 1 0 0 8 A 3 3 0 1 0 0 2 M -2 -4 L 1 -4 M -2 -1 L 1 -1",
          vaccine: "M -6 6 L 4 -4 M 2 -6 L 6 -2 M 4 -4 L 7 -7 M -7 7 L -5 5"
        };
        return map[name] || "M -5 0 L -1 4 L 6 -4";
      };
      for (let i = 0; i < pts.length; i++) {
        const cy = 136 + i * 72;
        ctx.rect({ x: 446, y: cy, width: 288, height: 56, rx: 10, fill: "#1e293b", stroke: PALETTE.ok, "stroke-width": 1.5 });
        ctx.circle({ cx: 474, cy: cy + 28, r: 16, fill: "#064e3b" });
        ctx.path({ d: iconPath(icons[i]), fill: "none", stroke: "#6ee7b7", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", transform: `translate(474, ${cy + 28})` });
        ctx.text({ x: 502, y: cy + 33, "font-size": 14, "font-weight": "bold", fill: "#f8fafc" }, pts[i]);
      }
    } else if (params.right.mode === "layered") {
      const rows = params.right.rows;
      const perRow = params.right.per_row;
      const totalUnits = rows * perRow;

      // 注射套管（微幅往返）
      const cannulaX = 420 + Math.sin(u * Math.PI * 4) * 8;
      ctx.rect({ x: cannulaX, y: 135, width: 36, height: 6, rx: 3, fill: "#94a3b8" });

      for (let r = 0; r < rows; r++) {
        const rowY = 150 + (180 / (rows + 1)) * (r + 1);
        ctx.line({ x1: 450, y1: rowY, x2: 730, y2: rowY, stroke: "#38bdf8", "stroke-width": 1.5, "stroke-dasharray": "4 4", opacity: 0.45 });

        for (let c = 0; c < perRow; c++) {
          const uIdx = r * perRow + c;
          const popThreshold = (uIdx / totalUnits) * 0.75;
          if (u >= popThreshold) {
            const unitProgress = Math.min(1, (u - popThreshold) / 0.12);
            const unitX = 475 + (230 / (perRow - 1 || 1)) * c;
            // 光圈
            ctx.circle({ cx: unitX, cy: rowY, r: 12 * unitProgress, fill: "none", stroke: PALETTE.ok, "stroke-width": 1.5, opacity: 0.6 });
            // 微粒
            ctx.circle({ cx: unitX, cy: rowY, r: 7 * unitProgress, fill: rightFill });
          }
        }
      }
    } else if (params.right.mode === "minimal_incision") {
      // 隱密切口：短切口在導板安全邊界內完成，並以虛線標示安全邊距（推薦組）
      const cutU = Math.min(1, u * 2.2);
      ctx.line({ x1: 548, y1: 235, x2: 548 + 44 * cutU, y2: 235, stroke: PALETTE.ok, "stroke-width": 3, "stroke-linecap": "round" });
      ctx.line({ x1: 520, y1: 200, x2: 660, y2: 200, stroke: "#94a3b8", "stroke-width": 1.5, "stroke-dasharray": "4 4", opacity: 0.6 });
      ctx.line({ x1: 520, y1: 270, x2: 660, y2: 270, stroke: "#94a3b8", "stroke-width": 1.5, "stroke-dasharray": "4 4", opacity: 0.6 });
      if (u >= 0.5) {
        ctx.circle({ cx: 590, cy: 235, r: 56, fill: "none", stroke: PALETTE.ok, "stroke-width": 1.5, opacity: 0.4 });
      }
    } else if (params.right.mode === "targeted_energy") {
      // 聚焦能量：多層光圈向單一焦點收斂，能量只作用於目標深度（推薦組）
      const focusU = Math.min(1, u * 1.5);
      for (let k = 0; k < 3; k++) {
        const r = (46 - k * 12) * (1 - 0.6 * focusU) + 6;
        ctx.circle({ cx: 590, cy: 235, r: r, fill: "none", stroke: PALETTE.accent, "stroke-width": 2, opacity: 0.5 + 0.2 * k });
      }
      ctx.circle({ cx: 590, cy: 235, r: 3 + 5 * focusU, fill: rightFill });
    } else if (CONTRAST_RIGHT_SPECIALTY.indexOf(params.right.mode) >= 0) {
      drawContrastRightSpecialty(ctx, params.right.mode, u);
    } else if (CONTRAST_RIGHT_BASE.indexOf(params.right.mode) >= 0) {
      drawContrastRightBase(ctx, params.right.mode, u);
    } else {
      ctx.circle({ cx: 590, cy: 235, r: 50, fill: rightFill, stroke: rightStroke, "stroke-width": 2 });
    }
    ctx.text({ x: 590, y: 395, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: PALETTE.ok }, params.right.footnote);
  }

  // Blueprint 3: 時間軸進程（逐步穩定）
  function drawTimeline(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    // 頂部解剖專科標題與法規免責小字（y <= 55）
    const isClinicalBase = TIMELINE_BASE.indexOf(params.connectors) >= 0 || TIMELINE_SPECIALTY.indexOf(params.connectors) >= 0 || params.connectors === "none";
    ctx.text({ x: 50, y: 52, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" },
      isClinicalBase ? "【臨床病程演進與健康管理】" : "【生理修復歷程與組織成熟】");
    ctx.text({ x: 750, y: 52, "text-anchor": "end", "font-size": 11, fill: "#64748b" }, "實際結果因人而異，須由醫師當面評估");

    // 計算當前進度階段（三階段切換，圖文緊密呼應）
    const stageIdx = u < 0.35 ? 0 : (u < 0.70 ? 1 : 2);
    const STAGE_CONFIGS = [
      { badge: "階段一·初期防護", fill: "#1e3a5f", stroke: "#38bdf8", textFill: "#93c5fd" },
      { badge: "階段二·修復重塑", fill: "#451a03", stroke: "#f59e0b", textFill: "#fbbf24" },
      { badge: "階段三·穩定隱痕", fill: "#064e3b", stroke: "#10b981", textFill: "#6ee7b7" }
    ];
    const sc = isClinicalBase ? Object.assign({}, STAGE_CONFIGS[stageIdx], { badge: CLINICAL_BADGES[stageIdx] }) : STAGE_CONFIGS[stageIdx];

    // 動態階段徽章與當前里程碑膠囊（y: 66..92）
    ctx.rect({ x: 50, y: 66, width: 130, height: 26, rx: 6, fill: sc.fill, stroke: sc.stroke, "stroke-width": 1.5 });
    ctx.text({ x: 115, y: 83, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: sc.textFill }, sc.badge);

    const curMilestone = (params.milestones && params.milestones[stageIdx]) ? params.milestones[stageIdx] : "";
    ctx.rect({ x: 190, y: 66, width: 105, height: 26, rx: 6, fill: "#334155", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.text({ x: 242, y: 83, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#ffffff" }, curMilestone);

    // 動態圖文解說文字（大字清晰隨進度切換，杜絕無圖文變化）
    const descs = (Array.isArray(params.stage_notes) && params.stage_notes.length === 3)
      ? params.stage_notes
      : (TIMELINE_STAGE_DESC[params.connectors] || TIMELINE_STAGE_DESC.none);
    const stageDescText = descs[stageIdx] || "";
    ctx.text({ x: 310, y: 84, "font-size": 13, "font-weight": "bold", fill: "#f1f5f9" }, stageDescText);

    // 中央組織基質主畫布（y: 102..332，高 230，隨階段注入微色溫演色）
    const matrixFills = ["#262d3d", "#2c2f3b", "#223348"];
    const curMatrixFill = matrixFills[stageIdx] || "#273549";
    ctx.rect({ x: 50, y: 102, width: 700, height: 230, rx: 14, fill: curMatrixFill, stroke: "#384a62" });

    // 專科修復歷程繪製
    const isSpecialty = TIMELINE_SPECIALTY.indexOf(params.connectors) >= 0;
    if (isSpecialty) {
      drawTimelineSpecialty(ctx, params.connectors, u, params.unit_fill);
    } else if (TIMELINE_BASE.indexOf(params.connectors) >= 0) {
      drawTimelineBase(ctx, params.connectors, u);
    } else {
      // 通用血管網絡
      const unitCount = params.units;
      if (params.connectors === "vessels") {
        const clamp01 = function (x) { return Math.max(0, Math.min(1, x)); };
        const trunkP = clamp01(u * 2.2);
        const vesselPath = function (d, progress, width) {
          ctx.path({
            d: d,
            fill: "none",
            stroke: PALETTE.blood,
            "stroke-width": width,
            "stroke-linecap": "round",
            pathLength: "100",
            "stroke-dasharray": "100",
            "stroke-dashoffset": String(100 * (1 - progress))
          });
        };
        // 上、下兩條主幹，各自從左右兩端向中央延伸
        vesselPath("M 70 120 L 400 120", trunkP, 4);
        vesselPath("M 730 120 L 400 120", trunkP, 4);
        vesselPath("M 70 310 L 400 310", trunkP, 4);
        vesselPath("M 730 310 L 400 310", trunkP, 4);
        // 由主幹分支到各單元（上下交替，依序長出）
        for (let i = 0; i < unitCount; i++) {
          const ux = 160 + (480 / (unitCount - 1 || 1)) * i;
          const uy = 205 + (i % 2 === 0 ? -16 : 16);
          const fromTop = i % 2 === 0;
          const startY = fromTop ? 120 : 310;
          const endY = fromTop ? uy - 36 : uy + 36;
          const midY = (startY + endY) / 2;
          const branchP = clamp01((u - 0.2 - 0.08 * i) * 3);
          vesselPath("M " + ux + " " + startY + " Q " + (ux + 10) + " " + midY + " " + ux + " " + endY, branchP, 3);
        }
      }

      // 傷口癒合連接：急性期彈性加壓帶（淡藍色）與冰敷雪花，隨進度淡出
      if (params.connectors === "wound_healing") {
        const bandOpacity = Math.max(0, 1 - u * 1.3);
        ctx.rect({ x: 80, y: 228, width: 640, height: 30, rx: 8, fill: "#7dd3fc", opacity: 0.3 * bandOpacity });
        for (let s = 0; s < 4; s++) {
          const bx = 120 + 480 * (s / 3);
          ctx.line({ x1: bx, y1: 228, x2: bx + 8, y2: 258, stroke: "#bae6fd", "stroke-width": 1.5, opacity: 0.5 * bandOpacity });
        }
        const flakeOpacity = Math.max(0, 0.9 - u * 1.2);
        for (let s = 0; s < 6; s++) {
          const sx = 120 + deterministicHash(s, 11) * 560;
          const sy = 120 + deterministicHash(s, 13) * 110;
          for (let arm = 0; arm < 3; arm++) {
            const ang = arm * Math.PI / 3;
            const dx = Math.cos(ang) * 9;
            const dy = Math.sin(ang) * 9;
            ctx.line({ x1: sx - dx, y1: sy - dy, x2: sx + dx, y2: sy + dy, stroke: "#bae6fd", "stroke-width": 1.5, opacity: flakeOpacity });
          }
        }
      }

      // 膠原重組：單元之間的纖維由波浪狀逐步拉直並沿組織排列
      if (params.connectors === "collagen_remodeling") {
        const straighten = 1 - Math.min(1, u);
        const spacing = 480 / (unitCount - 1 || 1);
        for (let i = 0; i + 1 < unitCount; i++) {
          const ax = 160 + spacing * i;
          const ay = 205 + (i % 2 === 0 ? -16 : 16);
          const bx = 160 + spacing * (i + 1);
          const by = 205 + ((i + 1) % 2 === 0 ? -16 : 16);
          const mx = (ax + bx) / 2;
          const my = (ay + by) / 2 + 26 * straighten * (i % 2 === 0 ? 1 : -1);
          ctx.path({
            d: "M " + ax + " " + ay + " Q " + mx + " " + my + " " + bx + " " + by,
            fill: "none",
            stroke: "#e2e8f0",
            "stroke-width": 2.5,
            "stroke-linecap": "round",
            opacity: 0.4 + 0.5 * u
          });
        }
      }

      // 組織單元（通用/血管模式下渲染）
      for (let i = 0; i < unitCount; i++) {
        const ux = 160 + (480 / (unitCount - 1 || 1)) * i;
        const uy = 205 + (i % 2 === 0 ? -16 : 16);

        let unitOpacity = 0.85;
        if (params.unit_effect === "mature") {
          unitOpacity = 0.45 + 0.55 * u;
        } else if (params.unit_effect === "fade") {
          unitOpacity = 1.0 - 0.55 * u;
        }

        const tlFill = PALETTE[params.unit_fill] || PALETTE.fat;
        if (params.unit_effect === "glow_restored") {
          ctx.circle({ cx: ux, cy: uy, r: 42, fill: "none", stroke: "#fde68a", "stroke-width": 3, opacity: 0.7 * u });
        }
        ctx.circle({ cx: ux, cy: uy, r: 35, fill: tlFill, stroke: strokeFor(params.unit_fill), "stroke-width": 2, opacity: unitOpacity });
        ctx.circle({ cx: ux, cy: uy, r: 22, fill: params.unit_fill === "fat" || !params.unit_fill ? "#fef08a" : "#ffffff", opacity: unitOpacity * (params.unit_fill === "fat" || !params.unit_fill ? 0.7 : 0.35) });
      }
    }

    // Phase 49-03：生理機轉微觀好處疊層動畫（流場暢通／減壓舒緩／結構支撐／屏障閉合）
    const cName = String(params.connectors || "none");
    const easeU = ctx.motion ? ctx.motion.easeOutCubic(u) : u;
    if (cName === "mucosal_clearance" || cName === "airway_mucosa_calm" || cName === "pelvic_microflow_restore" || cName === "vessels") {
      for (let lane = 0; lane < 3; lane++) {
        const ly = 148 + lane * 68;
        ctx.path({
          d: "M 90 " + ly + " C 260 " + (ly - 12 * (1 - easeU)) + ", 540 " + (ly + 12 * (1 - easeU)) + ", 710 " + ly,
          fill: "none", stroke: "#38bdf8", "stroke-width": 1.5, opacity: 0.22 + 0.35 * easeU
        });
        for (let pt = 0; pt < 3; pt++) {
          const pProg = (u * 1.4 + pt * 0.33 + lane * 0.12) % 1.0;
          const px = 95 + pProg * 610;
          ctx.circle({ cx: px, cy: ly, r: 3.2, fill: "#6ee7b7", opacity: Math.sin(pProg * Math.PI) * (0.4 + 0.55 * easeU) });
        }
      }
    } else if (cName === "nerve_regeneration" || cName === "structural_rehab" || cName === "meridian_unblock_healing" || cName === "tcm_meridian_harmony") {
      // 壓迫應力環向外舒展淡出＋訊號傳導光點
      const releaseR = 18 + 52 * easeU;
      ctx.circle({ cx: 400, cy: 217, r: releaseR, fill: "none", stroke: "#6ee7b7", "stroke-width": 1.8, opacity: clampNumber((1 - easeU) * 0.65, 0.08, 0.65) });
      ctx.path({ d: "M 105 217 Q 400 202 695 217", fill: "none", stroke: "#38bdf8", "stroke-width": 2, opacity: 0.25 + 0.5 * easeU });
      const sigX = 105 + ((u * 1.5) % 1.0) * 590;
      ctx.circle({ cx: sigX, cy: 213, r: 5.5, fill: "#fde047", opacity: 0.85 });
    } else if (cName === "collagen_remodeling" || cName === "scar_maturation" || cName === "skin_retraction" || cName === "bone_graft_integration" || cName === "bone_healing" || cName === "dental_pulp_healing") {
      // 膠原／骨小樑支撐網格隨進度平順編織成形
      for (let g = 0; g < 6; g++) {
        const gx = 120 + g * 104;
        const gAlpha = clampNumber((u - g * 0.08) / 0.25, 0, 1) * 0.45;
        ctx.line({ x1: gx, y1: 126, x2: gx + 52, y2: 308, stroke: "#6ee7b7", "stroke-width": 1.5, opacity: gAlpha });
        ctx.line({ x1: gx + 52, y1: 126, x2: gx, y2: 308, stroke: "#38bdf8", "stroke-width": 1.5, opacity: gAlpha * 0.8 });
      }
    } else {
      // 屏障閉合與發炎微粒平息（穩態修復）
      const sealW = 640 * easeU;
      ctx.line({ x1: 80, y1: 122, x2: 80 + sealW, y2: 122, stroke: "#6ee7b7", "stroke-width": 3.5, "stroke-linecap": "round", opacity: 0.75 });
      for (let d = 0; d < 5; d++) {
        const dx = 140 + d * 130;
        const dy = 170 + (d % 2) * 70;
        const shrink = clampNumber(1 - easeU * 0.8, 0.15, 1);
        ctx.circle({ cx: dx, cy: dy, r: 7 * shrink, fill: "#f59e0b", opacity: 0.45 * shrink });
      }
    }

    if (stageIdx === 2 && Array.isArray(params.red_flags) && params.red_flags.length > 0) {
      ctx.rect({ x: 70, y: 118, width: 660, height: 198, rx: 12, fill: "#450a0a", stroke: "#ef4444", "stroke-width": 2 });
      ctx.text({ x: 94, y: 152, "font-size": 16, "font-weight": "bold", fill: "#fecaca" }, "⚠️ 這些情況請儘速就醫");
      const rfs = params.red_flags.slice(0, 3);
      for (let i = 0; i < rfs.length; i++) {
        const ry = 172 + i * 44;
        ctx.rect({ x: 94, y: ry, width: 612, height: 34, rx: 8, fill: "#7f1d1d" });
        ctx.text({ x: 112, y: ry + 22, "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, `• ${rfs[i]}`);
      }
    }

    // 底部「非量化功能舒適度平緩趨勢帶」與漸進時間軸（y: 334..402，嚴禁百分比）
    ctx.path({
      d: "M 110 364 C 260 362, 430 345, 690 338 L 690 370 L 110 370 Z",
      fill: "#10b981",
      opacity: clampNumber(0.08 + 0.16 * u, 0.08, 0.24)
    });
    ctx.path({
      d: "M 110 364 C 260 362, 430 345, 690 338",
      fill: "none",
      stroke: "#334155",
      "stroke-width": 5,
      "stroke-linecap": "round"
    });
    ctx.path({
      d: "M 110 364 C 260 362, 430 345, 690 338",
      fill: "none",
      stroke: PALETTE.accent,
      "stroke-width": 5,
      "stroke-linecap": "round",
      pathLength: "100",
      "stroke-dashoffset": String((100 * (1 - u)).toFixed(2))
    });
    const currentProgX = 110 + (690 - 110) * u;

    // 三個里程碑點與標籤設定（全部 y <= 405，嚴格在安全區內）
    const nodePositions = [110, 400, 690];
    const nodeYs = [364, 351, 338];
    const thresholds = [0.05, 0.48, 0.92];
    const stageTimes = isClinicalBase ? ["病程初期", "病程中期", "長期追蹤"] : ["術後初期", "修復重塑期", "長期穩定"];

    // 進度線頂部動態時間跟隨膠囊 (Floating Time Bubble，嚴格在字幕與幾何安全區內)
    const bubbleX = clampNumber(currentProgX, 150, 650);
    const bubbleText = stageTimes[stageIdx] || "生理修復期";
    ctx.rect({ x: bubbleX - 38, y: 318, width: 76, height: 16, rx: 4, fill: "#0f172a", stroke: sc.stroke, "stroke-width": 1, opacity: 0.88 });
    ctx.text({ x: bubbleX, y: 330, "text-anchor": "middle", "font-size": 10, "font-weight": "bold", fill: sc.textFill }, bubbleText);

    for (let mIdx = 0; mIdx < 3; mIdx++) {
      const nx = nodePositions[mIdx];
      const ny = nodeYs[mIdx];
      const isReached = u >= thresholds[mIdx];
      const isActive = (mIdx === stageIdx);

      // 當前活躍階段動態脈動光環與金色修復微粒子綻放（Sparkle Dust）
      if (isActive) {
        const pulseR = ctx.motion ? (15 + 3 * (ctx.motion.breathing(u, 3, 0.3) - 1.0)) : 15;
        ctx.circle({ cx: nx, cy: ny, r: pulseR, fill: "url(#grad-healing-glow)", opacity: 0.75 });
        ctx.circle({ cx: nx, cy: ny, r: pulseR, fill: "none", stroke: sc.stroke, "stroke-width": 2, opacity: 0.85 });

        // 8 顆金色微粒子隨進度向外散開淡出（100% 確定性數學運算）
        const nodeProgress = clampNumber((u - thresholds[mIdx]) / 0.35, 0, 1);
        if (nodeProgress > 0 && nodeProgress < 0.95) {
          const sparkU = ctx.motion ? ctx.motion.easeOutCubic(nodeProgress) : nodeProgress;
          for (let sp = 0; sp < 8; sp++) {
            const ang = (sp / 8) * Math.PI * 2 + u * 1.5;
            const dist = 14 + sparkU * 16;
            const spx = nx + Math.cos(ang) * dist;
            const spy = ny + Math.sin(ang) * dist * 0.75;
            const spAlpha = Math.sin(nodeProgress * Math.PI) * 0.8;
            ctx.circle({ cx: spx, cy: spy, r: 2.2, fill: "#fef08a", opacity: clampNumber(spAlpha, 0, 1) });
          }
        }
      }

      ctx.circle({ cx: nx, cy: ny, r: 9, fill: isReached ? PALETTE.accent : "#334155", stroke: "#ffffff", "stroke-width": 2 });

      const milestoneText = params.milestones && params.milestones[mIdx] ? params.milestones[mIdx] : "";
      ctx.text(
        {
          x: nx,
          y: 382,
          "text-anchor": "middle",
          "font-size": isActive ? 14 : 13,
          "font-weight": isReached ? "bold" : "normal",
          fill: isReached ? (isActive ? "#ffffff" : "#93c5fd") : "#64748b",
          opacity: isReached ? 1.0 : 0.6
        },
        milestoneText
      );

      ctx.text(
        {
          x: nx,
          y: 398,
          "text-anchor": "middle",
          "font-size": 11,
          fill: isReached ? (isActive ? sc.textFill : "#94a3b8") : "#475569",
          opacity: isReached ? 0.95 : 0.5
        },
        stageTimes[mIdx]
      );
    }

    // 結尾預約卡切入前的柔和暗角過渡 (Vignette Transition)
    if (u >= 0.94) {
      const vAlpha = (u - 0.94) / 0.06;
      ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#000000", opacity: clampNumber(vAlpha * 0.35, 0, 0.35) });
    }
  }

// Blueprint 4: 皮膚分層能量傳遞（音波聚焦 SMAS 筋膜層 / 電波容積加熱真皮層）
  function drawSkinEnergy(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["表皮層", "真皮膠原層", "筋膜層"];
    const eColor = ctx.palette(params.energy_fill, PALETTE.accent);

    // 皮膚三層解剖橫切面（x: 90..710）
    // 1. 表皮層 (y: 130..180)
    ctx.rect({ x: 90, y: 130, width: 620, height: 50, rx: 6, fill: "#f7d9c4", opacity: 0.9 });
    ctx.text({ x: 145, y: 160, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#5c3a21" }, layers[0] || "表皮層");

    // 2. 真皮膠原層 (y: 182..282)
    ctx.rect({ x: 90, y: 182, width: 620, height: 100, rx: 6, fill: "#3b2f35", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.text({ x: 145, y: 236, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#fde9a8" }, layers[1] || "真皮膠原層");

    // 真皮層內膠原蛋白波浪纖維（隨 u 緊縮拉提）
    const tighten = Math.min(1, Math.max(0, (u - 0.3) / 0.6));
    for (let r = 0; r < 2; r++) {
      const baseY = 212 + r * 38 - tighten * 6;
      const amp = 12 - tighten * 5;
      const dStr =
        "M 210 " + baseY +
        " Q 260 " + (baseY - amp) + " 310 " + baseY +
        " T 410 " + baseY +
        " T 510 " + baseY +
        " T 610 " + baseY +
        " T 685 " + baseY;
      ctx.path({
        d: dStr,
        fill: "none",
        stroke: tighten > 0.4 ? PALETTE.ok : "#f6b93b",
        "stroke-width": 2.5 + tighten * 1.5,
        opacity: 0.8
      });
    }

    // 3. SMAS 筋膜層 (y: 284..348)
    ctx.rect({ x: 90, y: 284, width: 620, height: 64, rx: 6, fill: "#1e3a5f", stroke: eColor, "stroke-width": 2 });
    ctx.text({ x: 145, y: 321, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#e2e8f0" }, layers[2] || "筋膜層");

    // 探頭隨進度 u 沿表皮上方水平移動 (x: 240..620，注入平滑減速緩動)
    const probeProgress = ctx.motion ? ctx.motion.easeInOutQuad(Math.min(1, u / 0.8)) : Math.min(1, u / 0.8);
    const probeX = 240 + probeProgress * 380;
    ctx.rect({ x: probeX - 48, y: 66, width: 96, height: 42, rx: 8, fill: "#475569", stroke: "#cbd5e1", "stroke-width": 2 });
    ctx.rect({ x: probeX - 36, y: 108, width: 72, height: 18, rx: 4, fill: eColor });
    ctx.text({ x: probeX, y: 92, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#ffffff" }, params.probe_label);

    const nPoints = params.focal_points || 5;
    if (params.mode === "volumetric") {
      // 電波容積式加熱：由探頭向真皮層發散扇形熱場波弧（注入呼吸微律動）
      const heatPulse = ctx.motion ? ctx.motion.breathing(u, 2.8, 0.12) : 1.0;
      for (let w = 1; w <= 3; w++) {
        const wy = 165 + w * 32;
        const spread = (45 + w * 22) * heatPulse;
        ctx.path({
          d: "M " + (probeX - spread) + " " + wy + " Q " + probeX + " " + (wy + 24) + " " + (probeX + spread) + " " + wy,
          fill: "none",
          stroke: PALETTE.warn,
          "stroke-width": 3,
          opacity: clampNumber(0.75 * heatPulse, 0.3, 0.95)
        });
      }
      // 已掃過的真皮層均勻溫熱區（注入 2.5D 透光能量光球）
      for (let i = 0; i < nPoints; i++) {
        const fx = 240 + (380 / (nPoints - 1 || 1)) * i;
        const threshold = (i / nPoints) * 0.75;
        if (u >= threshold) {
          const glow = Math.min(1, (u - threshold) / 0.15);
          ctx.circle({ cx: fx, cy: 232, r: 24 * glow, fill: "url(#grad-energy-core)", opacity: 0.65 * glow });
          ctx.circle({ cx: fx, cy: 232, r: 9 * glow, fill: PALETTE.warn, opacity: 0.85 * glow });
        }
      }
    } else {
      // 音波聚焦模式：穿透表皮與真皮，精準匯聚於 SMAS 筋膜層形成熱凝結點（2.5D 高光聚焦波束）
      ctx.path({
        d: "M " + (probeX - 30) + " 126 L " + probeX + " 316 L " + (probeX + 30) + " 126 Z",
        fill: "url(#grad-energy-beam)",
        opacity: 0.45,
        stroke: eColor,
        "stroke-width": 1.5,
        "stroke-dasharray": "4 3"
      });
      for (let i = 0; i < nPoints; i++) {
        const fx = 240 + (380 / (nPoints - 1 || 1)) * i;
        const threshold = (i / nPoints) * 0.75;
        if (u >= threshold) {
          const p = Math.min(1, (u - threshold) / 0.12);
          ctx.circle({ cx: fx, cy: 316, r: 18 * p, fill: "url(#grad-healing-glow)", opacity: 0.85 });
          ctx.circle({ cx: fx, cy: 316, r: 15 * p, fill: "none", stroke: PALETTE.ok, "stroke-width": 2, opacity: 0.8 });
          ctx.circle({ cx: fx, cy: 316, r: 7 * p, fill: "#fde9a8", stroke: PALETTE.warn, "stroke-width": 1.5 });
        }
      }
    }

    // 底部三階段步驟說明（全部 y <= 410）
    const steps = params.step_labels || [];
    const sx = [180, 400, 620];
    const st = [0.05, 0.38, 0.72];
    for (let s = 0; s < 3; s++) {
      if (steps[s]) {
        const op = u >= st[s] ? Math.min(1, (u - st[s]) / 0.15) : 0.25;
        ctx.text(
          { x: sx[s], y: 395, "text-anchor": "middle", "font-size": 15, "font-weight": u >= st[s] ? "bold" : "normal", fill: s === 2 && u >= st[s] ? PALETTE.ok : "#cfe0f5", opacity: op },
          steps[s]
        );
      }
    }
  }

  // Blueprint 5: 雷射皮膚作用（皮秒光震波擊碎黑色素 / 飛梭分段微創光柱）
  function drawLaserAction(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["表皮角質層", "真皮基底層"];
    const bColor = ctx.palette(params.beam_fill, PALETTE.accent);

    // 皮膚雙層橫切面
    ctx.rect({ x: 90, y: 145, width: 620, height: 65, rx: 6, fill: "#f7d9c4", opacity: 0.9 });
    ctx.text({ x: 150, y: 182, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#5c3a21" }, layers[0] || "表皮角質層");

    ctx.rect({ x: 90, y: 212, width: 620, height: 135, rx: 6, fill: "#33272a", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.text({ x: 150, y: 285, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#fde9a8" }, layers[1] || "真皮基底層");

    // 頂部雷射發射器
    ctx.rect({ x: 350, y: 58, width: 140, height: 38, rx: 8, fill: "#475569", stroke: "#cbd5e1", "stroke-width": 2 });
    ctx.text({ x: 420, y: 82, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#ffffff" }, params.beam_label);

    if (params.mode === "fractional") {
      // 飛梭分段微創模式：發射多道平行微創光柱，保留柱間健康組織橋樑（注入能量光柱漸層）
      const cols = 6;
      for (let c = 0; c < cols; c++) {
        const cx = 250 + c * 68;
        const fireP = Math.max(0, Math.min(1, (u - c * 0.08) / 0.25));
        if (fireP > 0) {
          const beamH = 175 * fireP;
          ctx.rect({ x: cx - 5, y: 98, width: 10, height: beamH, rx: 3, fill: "url(#grad-energy-beam)", opacity: 0.85 });
          // 真皮新生修復光圈（注入癒合光暈）
          if (u >= 0.45) {
            const healP = Math.min(1, (u - 0.45) / 0.4);
            ctx.circle({ cx: cx, cy: 255, r: 18 * healP, fill: "url(#grad-healing-glow)", opacity: 0.8 * healP });
            ctx.circle({ cx: cx, cy: 255, r: 12 * healP, fill: PALETTE.ok, opacity: 0.5 * healP });
          }
        }
      }
      ctx.text({ x: 420, y: 332, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: PALETTE.ok }, params.target_label);
    } else {
      // 皮秒光震波擊碎色素模式（注入同心圓光震波漣漪）
      if (u >= 0.08 && u <= 0.72) {
        const pulseOp = Math.sin(((u - 0.08) / 0.64) * Math.PI);
        ctx.rect({ x: 412, y: 96, width: 16, height: 155, fill: "url(#grad-energy-beam)", opacity: 0.9 * pulseOp });
        const rip = ctx.motion ? ctx.motion.ripple(u, 0.1, 75) : { radius: (u - 0.08) * 65, opacity: pulseOp };
        ctx.circle({ cx: 420, cy: 255, r: 24 + rip.radius, fill: "none", stroke: "#fde9a8", "stroke-width": 2.5, opacity: clampNumber(rip.opacity * pulseOp, 0, 1) });
      }

      // 黑色素團塊 (u < 0.35 完整團塊 -> u >= 0.35 震碎為 14 顆微細粉塵向外散開並淡化)
      const rawShatterP = Math.max(0, Math.min(1, (u - 0.32) / 0.58));
      const shatterP = ctx.motion ? ctx.motion.easeOutCubic(rawShatterP) : rawShatterP;
      if (shatterP < 0.45) {
        const bigScale = 1 - shatterP * 1.4;
        ctx.circle({ cx: 420, cy: 255, r: Math.max(8, 36 * bigScale), fill: "#78350f", stroke: "#f6b93b", "stroke-width": 2, opacity: 1 - shatterP });
      }
      for (let i = 0; i < 14; i++) {
        const ang = (i / 14) * Math.PI * 2;
        const dist = 14 + shatterP * (55 + deterministicHash(i, 5) * 35);
        const px = 420 + Math.cos(ang) * dist;
        const py = 255 + Math.sin(ang) * dist * 0.65;
        const r = Math.max(2.5, 9 * (1 - shatterP * 0.55));
        const fadeOp = u > 0.75 ? Math.max(0.25, 1 - (u - 0.75) * 2.5) : 0.95;
        ctx.circle({ cx: px, cy: py, r: r, fill: "#b45309", stroke: "#fde9a8", "stroke-width": 1, opacity: fadeOp });
      }
      ctx.text({ x: 420, y: 332, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#fde9a8" }, params.target_label);
    }

    const steps = params.step_labels || [];
    const sx = [180, 420, 640];
    const st = [0.05, 0.35, 0.7];
    for (let s = 0; s < 3; s++) {
      if (steps[s]) {
        const op = u >= st[s] ? Math.min(1, (u - st[s]) / 0.15) : 0.25;
        ctx.text(
          { x: sx[s], y: 395, "text-anchor": "middle", "font-size": 15, "font-weight": u >= st[s] ? "bold" : "normal", fill: s === 2 && u >= st[s] ? PALETTE.ok : "#cfe0f5", opacity: op },
          steps[s]
        );
      }
    }
  }

  // Blueprint 6: 神經肌肉傳導阻斷與動態紋放鬆（肉毒桿菌素注射）
  function drawNeuromuscular(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const rawRelaxP = Math.max(0, Math.min(1, (u - 0.25) / 0.65));
    const relaxP = ctx.motion ? ctx.motion.easeOutCubic(rawRelaxP) : rawRelaxP;
    const bColor = ctx.palette(params.blocker_fill, PALETTE.ok);

    // 1. 頂部表皮動態紋曲線（隨 relaxP 逐漸平順舒展撫平）
    const foldDepth = 24 * (1 - 0.82 * relaxP);
    const skinPath =
      "M 120 98 L 280 98 Q 310 " + (98 + foldDepth) + " 340 98 " +
      "Q 400 " + (98 + foldDepth * 1.2) + " 460 98 " +
      "Q 490 " + (98 + foldDepth) + " 520 98 L 680 98";
    ctx.path({ d: skinPath, fill: "none", stroke: "#f7d9c4", "stroke-width": 6, "stroke-linecap": "round" });
    ctx.text({ x: 615, y: 82, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#f7d9c4" }, params.surface_label);

    // 2. 中央運動神經末梢（軸突終端球體，注入活體微律動）
    const nervePulse = ctx.motion ? ctx.motion.breathing(u, 2.0, 0.03) : 1.0;
    ctx.rect({ x: 382, y: 118, width: 36, height: 42, fill: "#64748b" });
    ctx.circle({ cx: 400, cy: 175, r: 38 * nervePulse, fill: "#334155", stroke: "#94a3b8", "stroke-width": 2.5 });
    ctx.text({ x: 265, y: 178, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#cfe0f5" }, params.nerve_label);

    // 神經傳導訊號點 vs 阻斷保護層（注入癒合微光）
    for (let i = 0; i < 5; i++) {
      const sx = 330 + i * 35;
      if (u < 0.45) {
        const phase = (u * 3 + i * 0.2) % 1;
        const dropY = 205 + phase * 45;
        // 回繞時訊號點在底部淡出、頂部淡入，不再瞬間跳回頂端
        // 三次方包絡：回繞前後一影格內透明度已低於 0.05，視覺上不可見
        const wrapEnv = Math.pow(Math.min(1, phase / 0.3), 3) * Math.pow(Math.min(1, (1 - phase) / 0.3), 3);
        ctx.circle({ cx: sx, cy: dropY, r: 5, fill: PALETTE.warn, opacity: (1 - relaxP * 0.7) * wrapEnv, "data-id": "signal-" + i });
      }
      if (u >= 0.25) {
        const shieldP = Math.min(1, (u - 0.25) / 0.3);
        ctx.rect({ x: sx - 12, y: 232, width: 24, height: 8, rx: 4, fill: "url(#grad-healing-glow)", opacity: 0.9 * shieldP });
        ctx.rect({ x: sx - 12, y: 232, width: 24, height: 8, rx: 4, fill: bColor, opacity: 0.65 * shieldP });
      }
    }

    // 3. 底部表情肌肉束（由緊繃收縮轉為舒張平順）
    const muscleW = 360 + relaxP * 120;
    const muscleX = 400 - muscleW / 2;
    const muscleColor = relaxP > 0.5 ? PALETTE.ok : PALETTE.blood;
    ctx.rect({ x: muscleX, y: 268, width: muscleW, height: 64, rx: 28, fill: muscleColor, opacity: 0.85, stroke: "#ffffff", "stroke-width": 2 });
    ctx.text({ x: 400, y: 306, "text-anchor": "middle", "font-size": 15, "font-weight": "bold", fill: "#ffffff" }, params.muscle_label);

    const steps = params.step_labels || [];
    const sx = [180, 400, 620];
    const st = [0.05, 0.35, 0.7];
    for (let s = 0; s < 3; s++) {
      if (steps[s]) {
        const op = u >= st[s] ? Math.min(1, (u - st[s]) / 0.15) : 0.25;
        ctx.text(
          { x: sx[s], y: 395, "text-anchor": "middle", "font-size": 15, "font-weight": u >= st[s] ? "bold" : "normal", fill: s === 2 && u >= st[s] ? PALETTE.ok : "#cfe0f5", opacity: op },
          steps[s]
        );
      }
    }
  }

  // Blueprint 7: 皮下凹陷分層支撐（玻尿酸填充）
  function drawDermalSupport(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["表皮輪廓層", "真皮皮下層"];
    const fColor = ctx.palette(params.filler_fill, PALETTE.gel);
    const rawLiftP = Math.max(0, Math.min(1, (u - 0.15) / 0.7));
    const liftP = ctx.motion ? ctx.motion.springGentle(rawLiftP) : rawLiftP;

    // 真皮與皮下組織基底框
    ctx.rect({ x: 90, y: 155, width: 620, height: 190, rx: 10, fill: "#273549", stroke: "#475569", "stroke-width": 1.5 });
    ctx.text({ x: 155, y: 325, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#94a3b8" }, layers[1] || "真皮皮下層");

    // 頂部表皮輪廓線（初始中央凹陷，隨凝膠支撐平順隆起，注入生物彈性回彈）
    const dipY = 215 - liftP * 62;
    ctx.path({
      d: "M 90 150 L 230 150 Q 400 " + dipY + " 570 150 L 710 150",
      fill: "none",
      stroke: "#f7d9c4",
      "stroke-width": 8,
      "stroke-linecap": "round"
    });
    ctx.text({ x: 155, y: 132, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#f7d9c4" }, layers[0] || "表皮輪廓層");

    // 分層凝膠微滴支撐點（注入 2.5D 半透明晶瑩凝膠與微律動）
    const count = params.droplets || 6;
    const gelBreathing = ctx.motion ? ctx.motion.breathing(u, 2.2, 0.06) : 1.0;
    for (let i = 0; i < count; i++) {
      const row = i % 2;
      const col = Math.floor(i / 2);
      const totalCols = Math.ceil(count / 2);
      const gx = 290 + (220 / (totalCols - 1 || 1)) * col;
      const gy = row === 0 ? 235 : 285;
      const appearP = Math.max(0, Math.min(1, (u - i * 0.09) / 0.2));
      if (appearP > 0) {
        ctx.circle({ cx: gx, cy: gy, r: 24 * appearP * gelBreathing, fill: "url(#grad-energy-core)", opacity: 0.5 * appearP });
        ctx.circle({ cx: gx, cy: gy, r: 14 * appearP, fill: fColor, opacity: 0.55 * appearP });
        ctx.circle({ cx: gx, cy: gy, r: 9 * appearP, fill: "#ffffff", opacity: 0.7 * appearP });
      }
    }

    ctx.text({ x: 635, y: 255, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: fColor }, params.filler_label);

    const steps = params.step_labels || [];
    const sx = [180, 400, 620];
    const st = [0.05, 0.35, 0.7];
    for (let s = 0; s < 3; s++) {
      if (steps[s]) {
        const op = u >= st[s] ? Math.min(1, (u - st[s]) / 0.15) : 0.25;
        ctx.text(
          { x: sx[s], y: 395, "text-anchor": "middle", "font-size": 15, "font-weight": u >= st[s] ? "bold" : "normal", fill: s === 2 && u >= st[s] ? PALETTE.ok : "#cfe0f5", opacity: op },
          steps[s]
        );
      }
    }
  }

// Blueprint 8: 粉瘤與皮下囊腫微創切除 (Punch / 旋轉切除、排空減壓、完整囊袋剝離)
  function drawCystExcision(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["表皮層", "皮下真皮層"];
    const sFill = ctx.palette(params.sac_fill, PALETTE.accent);

    // 1. 表皮層 (y: 125..175)
    ctx.rect({ x: 80, y: 125, width: 640, height: 50, rx: 6, fill: "#fed7aa", opacity: 0.95 });
    ctx.line({ x1: 80, y1: 125, x2: 720, y2: 125, stroke: "#d4a373", "stroke-width": 2.5 });
    ctx.text({ x: 140, y: 155, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#7c2d12" }, layers[0] || "表皮層");

    // 2. 皮下真皮層 (y: 177..345)
    ctx.rect({ x: 80, y: 177, width: 640, height: 168, rx: 6, fill: "#272228", stroke: "#475569", "stroke-width": 1.5 });
    ctx.text({ x: 140, y: 220, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fde9a8" }, layers[1] || "皮下真皮層");

    // 皮下正常脂肪細胞球 (背景襯托)
    for (let row = 0; row < 3; row++) {
      for (let col = 0; col < 6; col++) {
        const ax = col < 3 ? 180 + col * 45 : 490 + (col - 3) * 45;
        const ay = 205 + row * 45;
        ctx.circle({ cx: ax, cy: ay, r: 16, fill: PALETTE.fat, opacity: 0.25, stroke: "#ca8a04", "stroke-width": 1 });
      }
    }

    // 中央微創切口 (Punch Opening: x=388..412, y=123)
    ctx.rect({ x: 388, y: 123, width: 24, height: 54, fill: "#1e293b", stroke: PALETTE.accent, "stroke-width": 2 });

    const cx = 400;
    const baseCy = 255;

    if (u < 0.35) {
      // 階段 1：微創切口定位與局部麻醉浸潤，飽滿囊腫與完整包膜（注入活體微呼吸）
      const p1 = u / 0.35;
      const toolY = 60 + p1 * 55;
      const cystPulse = ctx.motion ? ctx.motion.breathing(u, 1.8, 0.03) : 1.0;
      // 微創打孔刀具
      ctx.rect({ x: 393, y: toolY, width: 14, height: 45, rx: 3, fill: "#94a3b8", stroke: "#ffffff", "stroke-width": 1.5 });
      ctx.polygon({ points: "393," + (toolY + 45) + " 407," + (toolY + 45) + " 400," + (toolY + 54), fill: sFill });
      ctx.text({ x: 400, y: toolY - 8, "text-anchor": "middle", "font-size": 12, fill: "#e2e8f0" }, "微旋轉打孔");

      // 飽滿粉瘤囊腫 (r=62，注入 2.5D 半透明組織漸層)
      ctx.circle({ cx: cx, cy: baseCy, r: 62 * cystPulse, fill: "url(#grad-tissue-subsurface)", opacity: 0.9 });
      ctx.circle({ cx: cx, cy: baseCy, r: 62 * cystPulse, fill: "#332220", opacity: 0.55, stroke: sFill, "stroke-width": 3.5 });
      // 內部角質碎屑核
      for (let k = 0; k < 9; k++) {
        const ang = (k / 9) * Math.PI * 2;
        const dist = 18 + (k % 3) * 12;
        ctx.circle({ cx: cx + Math.cos(ang) * dist, cy: baseCy + Math.sin(ang) * dist, r: 5, fill: "#fef08a", opacity: 0.85 });
      }
      ctx.text({ x: cx, y: baseCy + 5, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#ffffff" }, params.cyst_label);
      ctx.text({ x: cx + 75, y: baseCy - 30, "text-anchor": "start", "font-size": 11, fill: sFill }, params.sac_label);
      ctx.line({ x1: cx + 45, y1: baseCy - 20, x2: cx + 72, y2: baseCy - 28, stroke: sFill, "stroke-width": 1.2 });
    } else if (u < 0.70) {
      // 階段 2：減壓排空與引流，角質碎屑經微創孔流暢抽吸，囊壁塌陷（注入減速平滑收縮）
      const rawP2 = (u - 0.35) / 0.35;
      const p2 = ctx.motion ? ctx.motion.easeOutCubic(rawP2) : rawP2;
      const rNow = 62 - p2 * 32;

      // 負壓引流管
      ctx.rect({ x: 395, y: 80, width: 10, height: 80, fill: "#38bdf8", opacity: 0.85, stroke: "#ffffff", "stroke-width": 1 });
      ctx.text({ x: 400, y: 72, "text-anchor": "middle", "font-size": 11, fill: "#38bdf8" }, "負壓吸引");

      // 兩側向內加壓箭頭
      ctx.path({ d: "M 315 255 L 345 255 M 340 250 L 345 255 L 340 260", fill: "none", stroke: PALETTE.ok, "stroke-width": 2.5 });
      ctx.path({ d: "M 485 255 L 455 255 M 460 250 L 455 255 L 460 260", fill: "none", stroke: PALETTE.ok, "stroke-width": 2.5 });

      // 縮小塌陷中的囊腫
      ctx.circle({ cx: cx, cy: baseCy, r: rNow, fill: "#271c1b", stroke: sFill, "stroke-width": 2.5 });
      // 角質碎屑沿中心軸向上噴湧抽吸
      const flowCount = 6;
      for (let k = 0; k < flowCount; k++) {
        const fy = 240 - k * 22;
        ctx.circle({ cx: cx + Math.sin(k + p2 * 8) * 4, cy: fy, r: 4, fill: "#fef08a", opacity: 0.9 });
      }
      ctx.text({ x: cx, y: baseCy + 4, "text-anchor": "middle", "font-size": 11, fill: "#fde047" }, params.core_label);
    } else {
      // 階段 3：完整薄膜囊袋剝離抽出，傷口極小密合，防復發（注入金色癒合光暈）
      const rawP3 = (u - 0.70) / 0.30;
      const p3 = ctx.motion ? ctx.motion.easeOutCubic(rawP3) : rawP3;
      // 微創鑷子
      ctx.path({ d: "M 390 50 L 398 120 M 410 50 L 402 120", fill: "none", stroke: "#94a3b8", "stroke-width": 2 });

      // 被完整夾出開口的囊膜
      const sacY = 180 - p3 * 65;
      ctx.circle({ cx: cx, cy: sacY, r: 24, fill: "url(#grad-healing-glow)", opacity: 0.8 });
      ctx.circle({ cx: cx, cy: sacY, r: 18, fill: "none", stroke: PALETTE.ok, "stroke-width": 3 });
      ctx.text({ x: cx + 40, y: sacY + 4, "text-anchor": "start", "font-size": 12, "font-weight": "bold", fill: PALETTE.ok }, "完整囊壁已剝離");

      // 原皮下囊腔淨空
      ctx.circle({ cx: cx, cy: baseCy, r: 35, fill: "#1e1e24", stroke: "#475569", "stroke-width": 1.5, "stroke-dasharray": "4 4" });
      ctx.text({ x: cx, y: baseCy + 4, "text-anchor": "middle", "font-size": 11, fill: "#94a3b8" }, "乾淨囊腔無殘留");

      // 微創傷口細線密合 (y=125)
      ctx.line({ x1: 395, y1: 125, x2: 405, y2: 125, stroke: PALETTE.ok, "stroke-width": 3 });
      ctx.circle({ cx: 400, cy: 125, r: 4, fill: PALETTE.ok });
    }

    drawStepPills(ctx, params.step_labels, u);
  }

  // Blueprint 9: 甲溝炎嵌甲側切與甲床基質重整 (縱切移除嵌甲刺、甲床根部重整)
  function drawNailMatrix(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const mFill = ctx.palette(params.matrix_fill, PALETTE.warn);

    // 趾端整體輪廓 (俯視視角)
    ctx.rect({ x: 220, y: 80, width: 360, height: 275, rx: 45, fill: "#fed7aa", stroke: "#d4a373", "stroke-width": 2 });

    // 側甲襞與近端甲襞標示
    ctx.text({ x: 255, y: 220, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#7c2d12" }, params.fold_label);
    ctx.text({ x: 400, y: 105, "text-anchor": "middle", "font-size": 12, fill: "#9a3412" }, "近端甲襞");

    // 甲床基底 (y: 120..315)
    ctx.rect({ x: 275, y: 120, width: 250, height: 195, rx: 10, fill: "#f43f5e", opacity: 0.28 });

    // 主體健康趾甲板 (x: 320..525)
    ctx.rect({ x: 320, y: 120, width: 205, height: 190, rx: 6, fill: "#e2e8f0", opacity: 0.92, stroke: "#cbd5e1", "stroke-width": 1.5 });
    ctx.text({ x: 425, y: 220, "text-anchor": "middle", "font-size": 15, "font-weight": "bold", fill: "#334155" }, params.nail_label);

    // 左側嵌甲條 (x: 280..320)
    const spiculeX = 280;
    const spiculeW = 40;

    if (u < 0.35) {
      // 階段 1：嵌甲刺入紅腫肉芽，游離探針探查
      const p1 = u / 0.35;
      // 發炎紅腫暈
      const flareR = 24 + Math.sin(p1 * Math.PI * 4) * 4;
      ctx.circle({ cx: 282, cy: 260, r: flareR, fill: PALETTE.blood, opacity: 0.65 });
      ctx.circle({ cx: 282, cy: 260, r: 10, fill: PALETTE.warn, opacity: 0.85 });
      ctx.text({ x: 190, y: 265, "text-anchor": "end", "font-size": 11, "font-weight": "bold", fill: PALETTE.blood }, "嵌甲紅腫肉芽");

      // 嵌甲條尚連在甲板上
      ctx.rect({ x: spiculeX, y: 120, width: spiculeW, height: 190, rx: 4, fill: "#e2e8f0", opacity: 0.95, stroke: PALETTE.warn, "stroke-width": 2 });
      ctx.text({ x: 300, y: 200, "text-anchor": "middle", "font-size": 11, fill: PALETTE.warn }, params.spicule_label);

      // 游離探針
      const probeY = 320 - p1 * 50;
      ctx.line({ x1: 275, y1: probeY + 30, x2: 282, y2: probeY, stroke: "#38bdf8", "stroke-width": 3, "stroke-linecap": "round" });
    } else if (u < 0.70) {
      // 階段 2：縱向直線切開，整條嵌甲刺垂直夾除抽出
      const p2 = (u - 0.35) / 0.35;
      // 縱向垂直切割手術線 (x=320)
      ctx.line({ x1: 320, y1: 110, x2: 320, y2: 315, stroke: "#38bdf8", "stroke-width": 2.5, "stroke-dasharray": "4 3" });

      // 嵌甲條被鑷子夾出向左上方移出
      const liftX = spiculeX - p2 * 50;
      const liftY = 120 - p2 * 25;
      ctx.rect({ x: liftX, y: liftY, width: spiculeW, height: 190, rx: 4, fill: "#cbd5e1", opacity: 0.9, stroke: PALETTE.accent, "stroke-width": 1.5 });
      ctx.text({ x: liftX + 20, y: liftY + 95, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: PALETTE.accent }, "夾除");

      // 發炎紅腫縮小
      ctx.circle({ cx: 282, cy: 260, r: 16 * (1 - p2 * 0.5), fill: PALETTE.blood, opacity: 0.4 });
      ctx.text({ x: 300, y: 178, "text-anchor": "middle", "font-size": 11, fill: "#38bdf8" }, "縱向側切");
    } else {
      // 階段 3：甲根基質破壞重整 (Matrixectomy)，避免復發，甲溝平復
      const p3 = (u - 0.70) / 0.30;
      // 左側基質深層生長角 (x: 280..320, y: 115..135)
      ctx.rect({ x: 280, y: 115, width: 40, height: 26, rx: 4, fill: mFill, opacity: 0.85 });
      // 治療探頭施加微熱/化學修復光芒
      const pulse = 0.5 + 0.5 * Math.sin(p3 * Math.PI * 6);
      ctx.circle({ cx: 300, cy: 128, r: 14 * pulse, fill: "none", stroke: PALETTE.ok, "stroke-width": 2.5 });
      ctx.text({ x: 235, y: 132, "text-anchor": "end", "font-size": 11, "font-weight": "bold", fill: PALETTE.ok }, "甲母質重整");

      // 左側甲溝平整，無紅腫
      ctx.path({ d: "M 280 145 Q 285 240 285 310", fill: "none", stroke: PALETTE.ok, "stroke-width": 3 });
      ctx.text({ x: 245, y: 270, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: PALETTE.ok }, "平整甲溝");
      ctx.text({ x: 300, y: 220, "text-anchor": "middle", "font-size": 11, fill: "#94a3b8" }, "不再向內生長");
    }

    drawStepPills(ctx, params.step_labels, u);
  }

  // Blueprint 10: 微創螺旋刀刮除抽吸／皮下脂肪抽吸與鬆解
  function drawSubdermalCurettage(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["真皮深層", "皮下脂肪層"];
    const tFill = ctx.palette(params.tool_fill, PALETTE.accent);

    // 1. 表皮與真皮深層 (y: 120..195)
    ctx.rect({ x: 80, y: 120, width: 640, height: 75, rx: 6, fill: "#fed7aa", opacity: 0.95 });
    ctx.line({ x1: 80, y1: 120, x2: 720, y2: 120, stroke: "#d4a373", "stroke-width": 2.5 });
    // 微細毛囊示意
    for (let h = 0; h < 6; h++) {
      const hx = 180 + h * 85;
      ctx.path({ d: "M " + (hx - 3) + " 110 L " + hx + " 165", fill: "none", stroke: "#475569", "stroke-width": 2 });
    }
    ctx.text({ x: 135, y: 155, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#7c2d12" }, layers[0] || "真皮深層");

    // 2. 皮下脂肪與頂漿腺目標層 (y: 197..345)
    ctx.rect({ x: 80, y: 197, width: 640, height: 148, rx: 6, fill: "#272228", stroke: "#475569", "stroke-width": 1.5 });
    ctx.text({ x: 135, y: 235, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#fde9a8" }, layers[1] || "皮下層次");

    // 真皮下微血管網 (保護層 y=197)
    ctx.line({ x1: 80, y1: 197, x2: 720, y2: 197, stroke: "#ef4444", "stroke-width": 1.8, "stroke-dasharray": "6 4" });
    ctx.text({ x: 650, y: 192, "text-anchor": "middle", "font-size": 10, fill: "#fca5a5" }, "真皮微血管網(保留)");

    // 左側微創小切口 (y=265)
    ctx.rect({ x: 76, y: 255, width: 12, height: 24, rx: 2, fill: "#1e293b", stroke: PALETTE.accent, "stroke-width": 2 });

    // 腺體顆粒陣列 (頂漿腺 / 脂肪腺球)
    const nGlands = 10;
    const sweepLimit = u >= 0.35 ? Math.min(nGlands, Math.floor(((u - 0.35) / 0.35) * nGlands)) : 0;

    for (let g = 0; g < nGlands; g++) {
      const gx = 210 + g * 48;
      const gy = 245 + (g % 2) * 26;
      if (g >= sweepLimit) {
        // 未刮除之腺體 (金黃色腺體球群)
        ctx.circle({ cx: gx, cy: gy, r: 12, fill: PALETTE.fat, stroke: "#d97706", "stroke-width": 1.5 });
        ctx.circle({ cx: gx - 3, cy: gy - 3, r: 4, fill: "#fef08a" });
      } else {
        // 已刮除抽吸區域：乾淨平復
        ctx.circle({ cx: gx, cy: gy, r: 6, fill: "none", stroke: PALETTE.ok, "stroke-width": 1, opacity: 0.4 });
      }
    }

    // 螺旋旋轉刮刀導管 (Cannula)
    let tipX = 140;
    if (u < 0.35) {
      tipX = 120 + (u / 0.35) * 80;
    } else if (u < 0.70) {
      tipX = 200 + ((u - 0.35) / 0.35) * 460;
    } else {
      tipX = 660;
    }

    // 導管金屬管身
    ctx.rect({ x: 80, y: 256, width: tipX - 80, height: 16, rx: 4, fill: "#94a3b8", stroke: "#cbd5e1", "stroke-width": 1.5 });
    // 刀頭旋轉窗口
    ctx.rect({ x: tipX - 22, y: 254, width: 22, height: 20, rx: 3, fill: "#0f172a", stroke: tFill, "stroke-width": 2 });

    if (u >= 0.35 && u < 0.70) {
      // 刀頭高速旋轉光弧
      ctx.circle({ cx: tipX - 11, cy: 264, r: 14, fill: "none", stroke: tFill, "stroke-width": 2.5, "stroke-dasharray": "6 4" });
      // 碎屑沿導管向左真空抽吸
      for (let s = 0; s < 4; s++) {
        const sx = tipX - 45 - s * 55;
        if (sx > 85) {
          ctx.circle({ cx: sx, cy: 264, r: 3, fill: "#fef08a", opacity: 0.85 });
        }
      }
      ctx.text({ x: tipX, y: 240, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: tFill }, "旋轉刮吸中");
    } else if (u >= 0.70) {
      ctx.text({ x: 420, y: 265, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: PALETTE.ok }, "頂漿腺全數清除，平整清爽");
    }

    drawStepPills(ctx, params.step_labels, u);
  }

// Blueprint 11: 中下臉 SMAS 筋膜深層拉皮手術 (Deep Plane Facelift & Periosteum Anchoring)
  function drawDeepPlaneFacelift(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["表皮輪廓層", "SMAS筋膜層", "堅韌骨膜基底"];
    const sFill = ctx.palette(params.suture_fill, PALETTE.accent);
    const smasLabel = params.smas_label || "SMAS筋膜瓣";
    const anchorLabel = params.anchor_label || "骨膜錨定點";
    const ligLabel = params.ligament_label || "維持韌帶";

    // 頂部解剖圖層標籤
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【顏面深層解剖縱深】");
    ctx.rect({ x: 190, y: 42, width: 100, height: 22, rx: 4, fill: "#fed7aa", opacity: 0.9 });
    ctx.text({ x: 240, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#7c2d12" }, layers[0]);
    ctx.rect({ x: 300, y: 42, width: 100, height: 22, rx: 4, fill: "#d97706", opacity: 0.85 });
    ctx.text({ x: 350, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#ffffff" }, layers[1]);
    ctx.rect({ x: 410, y: 42, width: 100, height: 22, rx: 4, fill: "#334155", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.text({ x: 460, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#93c5fd" }, layers[2]);

    // 1. 深層骨骼基底 (顳骨與顴骨弓堅韌骨膜)
    ctx.path({
      d: "M 400 130 Q 480 125 550 145 L 565 295 Q 490 310 420 330 Z",
      fill: "#182234",
      stroke: "#475569",
      "stroke-width": 2
    });
    ctx.text({ x: 505, y: 155, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#93c5fd" }, anchorLabel);

    // 耳朵外廓 (耳前切口標定線與耳垂)
    ctx.path({
      d: "M 525 180 Q 565 175 565 220 Q 565 260 540 270 Q 530 285 520 285 Q 515 270 525 255 Z",
      fill: "#334155",
      stroke: "#64748b",
      "stroke-width": 1.5
    });
    ctx.circle({ cx: 526, cy: 275, r: 8, fill: "#fbcfe8", stroke: "#e879f9", "stroke-width": 1.5 });
    ctx.text({ x: 575, y: 278, "font-size": 10, fill: "#f0abfc" }, "耳垂(無拉扯)");

    // 耳屏前天然輪廓隱痕切口線
    ctx.line({ x1: 512, y1: 170, x2: 512, y2: 270, stroke: PALETTE.accent, "stroke-width": 2.5, "stroke-dasharray": "4 3" });
    ctx.text({ x: 519, y: 176, "text-anchor": "start", "font-size": 11, "font-weight": "bold", fill: PALETTE.accent }, "微創隱痕切口");

    // 計算筋膜上提與緊實位移 (45度向量提拉，注入生物筋膜彈性回彈)
    let liftX = 0;
    let liftY = 0;
    if (u >= 0.35 && u < 0.70) {
      const rawP2 = (u - 0.35) / 0.35;
      const p2 = ctx.motion ? ctx.motion.springGentle(rawP2) : rawP2;
      liftX = p2 * 32;
      liftY = -p2 * 32;
    } else if (u >= 0.70) {
      liftX = 32;
      liftY = -32;
    }

    // 2. SMAS 筋膜瓣與面頰組織 (琥珀金色 2.5D 高光筋膜層)
    const cheekX = 260 + liftX;
    const cheekY = 240 + liftY;
    const jowlX = 320 + liftX * 0.8;
    const jowlY = 325 + liftY * 0.8;

    ctx.path({
      d: "M " + (cheekX + 30) + " 170 Q " + (cheekX - 60) + " " + cheekY + " " + jowlX + " " + jowlY + " Q 410 " + (330 + liftY * 0.5) + " 490 285 L 490 190 Z",
      fill: "url(#grad-fascia-sheen)",
      opacity: 0.55,
      stroke: "#fbbf24",
      "stroke-width": 2
    });
    ctx.text({ x: cheekX - 10, y: cheekY - 10, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fde68a" }, smasLabel);

    // 3. 面部維持韌帶 (顴骨韌帶與咬肌韌帶)
    const lig1X = 385;
    const lig1Y = 210;
    const lig2X = 415;
    const lig2Y = 290;

    if (u < 0.35) {
      // 階段 1：維持韌帶緊繃束縛，解離刀具進入深層間隙鬆解
      const p1 = u / 0.35;
      ctx.line({ x1: 460, y1: 190, x2: lig1X, y2: lig1Y, stroke: "#ef4444", "stroke-width": 3 });
      ctx.line({ x1: 470, y1: 275, x2: lig2X, y2: lig2Y, stroke: "#ef4444", "stroke-width": 3 });
      ctx.text({ x: lig1X - 10, y: lig1Y - 8, "font-size": 11, "font-weight": "bold", fill: "#fca5a5" }, ligLabel + "(束縛)");

      // 微創解離指示箭頭深入深層間隙
      const cutX = 505 - p1 * 85;
      const cutY = 205 + p1 * 30;
      ctx.circle({ cx: cutX, cy: cutY, r: 7, fill: PALETTE.accent, stroke: "#ffffff", "stroke-width": 1.5 });
      ctx.line({ x1: cutX + 15, y1: cutY - 10, x2: cutX, y2: cutY, stroke: PALETTE.accent, "stroke-width": 2 });
      ctx.text({ x: 390, y: 150, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: PALETTE.accent }, "深層間隙解離維持韌帶");
    } else {
      // 階段 2 & 3：韌帶已徹底鬆解，釋放拘束
      ctx.line({ x1: 460, y1: 190, x2: lig1X + 10, y2: lig1Y - 5, stroke: PALETTE.ok, "stroke-width": 1.5, "stroke-dasharray": "3 3" });
      ctx.line({ x1: 470, y1: 275, x2: lig2X + 10, y2: lig2Y - 5, stroke: PALETTE.ok, "stroke-width": 1.5, "stroke-dasharray": "3 3" });
      ctx.text({ x: lig1X - 20, y: lig1Y - 8, "font-size": 11, fill: PALETTE.ok }, "韌帶已徹底鬆解");
    }

    if (u >= 0.35 && u < 0.70) {
      // 階段 2：45度立體向後上方提拉，堅韌骨膜剛性縫合錨定
      ctx.line({ x1: 340, y1: 270, x2: 460, y2: 150, stroke: sFill, "stroke-width": 3.5 });
      ctx.polygon({ points: "460,150 445,155 455,165", fill: sFill });
      ctx.text({ x: 420, y: 195, "font-size": 12, "font-weight": "bold", fill: sFill }, "45°向量提拉");

      // 骨膜錨定縫線針腳 (三道高張力固定縫線)
      for (let s = 0; s < 3; s++) {
        const sy = 180 + s * 38;
        ctx.circle({ cx: 495, cy: sy, r: 6, fill: sFill, stroke: "#ffffff", "stroke-width": 1.5 });
        ctx.line({ x1: 475, y1: sy, x2: 505, y2: sy, stroke: sFill, "stroke-width": 2.5 });
      }
      ctx.text({ x: 500, y: 325, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: sFill }, "剛性鎖定骨膜");
    } else if (u >= 0.70) {
      // 階段 3：骨膜承載全部張力，表皮零張力順應覆蓋
      for (let s = 0; s < 3; s++) {
        const sy = 180 + s * 38;
        ctx.circle({ cx: 495, cy: sy, r: 5, fill: PALETTE.ok, stroke: "#ffffff", "stroke-width": 1.5 });
      }
      // 表皮輪廓線緊實飽滿
      ctx.path({
        d: "M 230 140 Q 280 200 290 280 Q 350 330 480 305",
        fill: "none",
        stroke: PALETTE.ok,
        "stroke-width": 3
      });
      ctx.text({ x: 300, y: 360, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: PALETTE.ok }, "輪廓緊緻拉提，動態表情自然");
      ctx.text({ x: 500, y: 325, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: PALETTE.ok }, "骨膜承受全部拉力");
      ctx.text({ x: 512, y: 300, "text-anchor": "middle", "font-size": 10, fill: "#94a3b8" }, "表皮零張力無壓縫合");
    }

    drawStepPills(ctx, params.step_labels, u);
  }

  // Blueprint 12: 天鵝頸闊頸肌馬甲對縫拉皮術 (Corset Platysmaplasty & Submental Cervicoplasty)
  function drawCorsetPlatysmaplasty(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const layers = params.layer_labels || ["表皮與皮下層", "闊頸肌與深層墊", "頸前筋膜深層"];
    const sFill = ctx.palette(params.suture_fill, PALETTE.accent);
    const mLabel = params.muscle_label || "兩側闊頸肌";
    const fLabel = params.fat_label || "深層脂肪墊";
    const sutLabel = params.suture_label || "馬甲式對縫";

    // 頂部解剖圖層標籤
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【下顎頸部解剖架構】");
    ctx.rect({ x: 190, y: 42, width: 105, height: 22, rx: 4, fill: "#fed7aa", opacity: 0.9 });
    ctx.text({ x: 242, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#7c2d12" }, layers[0]);
    ctx.rect({ x: 305, y: 42, width: 105, height: 22, rx: 4, fill: "#dc2626", opacity: 0.85 });
    ctx.text({ x: 357, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#ffffff" }, layers[1]);
    ctx.rect({ x: 420, y: 42, width: 105, height: 22, rx: 4, fill: "#334155", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.text({ x: 472, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#93c5fd" }, layers[2]);

    // 主圖：下顎與前頸前視解剖區 (x: 60..510)
    const midX = 285;

    // 下巴骨弓 (Mandible Arch)
    ctx.path({
      d: "M 130 135 Q " + midX + " 105 440 135 L 430 155 Q " + midX + " 125 140 155 Z",
      fill: "#475569",
      stroke: "#94a3b8",
      "stroke-width": 1.5
    });
    ctx.text({ x: midX, y: 100, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#e2e8f0" }, "下巴骨下緣");

    // 下巴天然皮摺 2cm 微創切口
    ctx.line({ x1: midX - 25, y1: 125, x2: midX + 25, y2: 125, stroke: PALETTE.accent, "stroke-width": 3 });
    ctx.text({ x: midX, y: 140, "text-anchor": "middle", "font-size": 10, "font-weight": "bold", fill: PALETTE.accent }, "2cm微創隱痕切口");

    // 兩側闊頸肌分離寬度 (Diastasis Gap，注入肌肉彈力拉攏回彈)
    let halfGap = 36;
    if (u >= 0.35 && u < 0.70) {
      const rawP2 = (u - 0.35) / 0.35;
      const p2 = ctx.motion ? ctx.motion.springGentle(rawP2) : rawP2;
      halfGap = Math.max(0, 36 * (1 - p2));
    } else if (u >= 0.70) {
      halfGap = 0;
    }

    // 左側闊頸肌肌束 (Platysma Left)
    const leftEdge = midX - halfGap;
    ctx.path({
      d: "M 140 160 L " + leftEdge + " 160 L " + leftEdge + " 340 L 150 340 Z",
      fill: "#991b1b",
      opacity: 0.8,
      stroke: "#ef4444",
      "stroke-width": 1.5
    });
    // 肌纖維條紋
    for (let f = 0; f < 3; f++) {
      ctx.line({ x1: 160 + f * 30, y1: 170, x2: 155 + f * 30, y2: 330, stroke: "#b91c1c", "stroke-width": 1 });
    }

    // 右側闊頸肌肌束 (Platysma Right)
    const rightEdge = midX + halfGap;
    ctx.path({
      d: "M " + rightEdge + " 160 L 430 160 L 420 340 L " + rightEdge + " 340 Z",
      fill: "#991b1b",
      opacity: 0.8,
      stroke: "#ef4444",
      "stroke-width": 1.5
    });
    for (let f = 0; f < 3; f++) {
      ctx.line({ x1: 340 + f * 30, y1: 170, x2: 345 + f * 30, y2: 330, stroke: "#b91c1c", "stroke-width": 1 });
    }
    ctx.text({ x: 190, y: 240, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fca5a5" }, mLabel);
    ctx.text({ x: 380, y: 240, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fca5a5" }, mLabel);

    // 中央間隙與深層脂肪墊
    if (halfGap > 5) {
      let fatOpacity = 0.9;
      if (u < 0.35) {
        fatOpacity = 0.9 * (1 - (u / 0.35) * 0.7);
      } else {
        fatOpacity = 0.2;
      }
      for (let k = 0; k < 6; k++) {
        const fy = 180 + k * 26;
        ctx.circle({ cx: midX, cy: fy, r: 10, fill: PALETTE.fat, opacity: fatOpacity, stroke: "#d97706", "stroke-width": 1 });
      }
      if (u < 0.35) {
        ctx.text({ x: midX, y: 260, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fef08a" }, fLabel);
        ctx.text({ x: midX, y: 355, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: PALETTE.accent }, "直視微創修整深層脂肪墊");
      }
    }

    // 階段 2 & 3：馬甲式交疊對縫 (Corset Sutures)
    if (u >= 0.35) {
      const nStitches = 6;
      const progressStitches = u < 0.70 ? Math.floor(((u - 0.35) / 0.35) * nStitches) : nStitches;
      for (let i = 0; i < progressStitches; i++) {
        const sy = 175 + i * 27;
        const lx = midX - halfGap - 6;
        const rx = midX + halfGap + 6;
        // 馬甲交叉穿線
        ctx.line({ x1: lx, y1: sy - 10, x2: rx, y2: sy + 10, stroke: sFill, "stroke-width": 2.5 });
        ctx.line({ x1: lx, y1: sy + 10, x2: rx, y2: sy - 10, stroke: sFill, "stroke-width": 2.5 });
        ctx.circle({ cx: lx, cy: sy, r: 3, fill: "#ffffff" });
        ctx.circle({ cx: rx, cy: sy, r: 3, fill: "#ffffff" });
      }
      if (u < 0.70) {
        ctx.text({ x: midX, y: 355, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: sFill }, sutLabel + "：雙向交疊收緊");
      } else {
        ctx.text({ x: midX, y: 355, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: PALETTE.ok }, "闊頸肌馬甲吊帶完全成型");
      }
    }

    // 右側側顏頸角對比視圖 (x: 535..750)
    ctx.rect({ x: 535, y: 95, width: 215, height: 265, rx: 12, fill: "#111827", stroke: "#374151", "stroke-width": 1.5 });
    ctx.text({ x: 642, y: 125, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#94a3b8" }, "下顎頸角 (側顏透視)");

    if (u < 0.70) {
      // 術前/術中：火雞脖鈍角 > 120 度
      ctx.path({
        d: "M 560 160 Q 640 160 670 170 Q 630 220 625 280 L 625 320",
        fill: "none",
        stroke: "#f87171",
        "stroke-width": 3,
        "stroke-dasharray": "4 3"
      });
      ctx.circle({ cx: 640, cy: 195, r: 6, fill: "#ef4444" });
      ctx.text({ x: 642, y: 245, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#f87171" }, "術前：>120° 鈍角");
      ctx.text({ x: 642, y: 268, "text-anchor": "middle", "font-size": 10, fill: "#9ca3af" }, "脂肪下垂＋肌肉分離");
    } else {
      // 術後：俐落 90 度天鵝頸夾角
      ctx.path({
        d: "M 560 160 Q 640 160 670 170 L 595 235 L 595 320",
        fill: "none",
        stroke: PALETTE.ok,
        "stroke-width": 3.5
      });
      // 90 度角標記
      ctx.rect({ x: 595, y: 220, width: 14, height: 14, fill: "none", stroke: PALETTE.ok, "stroke-width": 1.5 });
      ctx.circle({ cx: 595, cy: 235, r: 5, fill: PALETTE.ok });
      ctx.text({ x: 642, y: 245, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: PALETTE.ok }, "術後：<90° 天鵝頸");
      ctx.text({ x: 642, y: 268, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#a7f3d0" }, "俐落下顎輪廓線");
    }

    drawStepPills(ctx, params.step_labels, u);
  }


  // Blueprint 13: 專科外科截骨、剛性固定與神經保護 (Surgical Action DSL)
  function drawSurgicalAction(ctx, params, u) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });

    const boneLabel = params.bone_label || "下顎骨端";
    const nerveLabel = params.nerve_label || "頦神經";
    const incLabel = params.incision_label || "口內隱痕";
    const fixLabel = params.fixation_label || "純鈦板釘";
    const isProtected = params.protect_nerve !== false;
    const shiftMm = typeof params.bone_shift_mm === "number" ? params.bone_shift_mm : 6;

    // 頂部解剖專科標題與標籤膠囊
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【專科骨骼解剖與剛性固定】");
    ctx.rect({ x: 260, y: 42, width: 105, height: 22, rx: 4, fill: "#334155", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.text({ x: 312, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#93c5fd" }, boneLabel);
    ctx.rect({ x: 375, y: 42, width: 105, height: 22, rx: 4, fill: "#1e3a5f", stroke: PALETTE.ok, "stroke-width": 1.5 });
    ctx.text({ x: 427, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#38bdf8" }, incLabel);
    ctx.rect({ x: 490, y: 42, width: 110, height: 22, rx: 4, fill: "#451a03", stroke: "#f59e0b", "stroke-width": 1.5 });
    ctx.text({ x: 545, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fbbf24" }, fixLabel);

    // 1. 固定骨骼基底
    ctx.path({
      d: "M 200 130 Q 320 120 440 120 Q 560 120 600 170 L 590 220 Q 500 210 400 215 Q 300 220 200 225 Z",
      fill: "#1e293b",
      stroke: "#475569",
      "stroke-width": 2
    });
    ctx.line({ x1: 260, y1: 145, x2: 380, y2: 155, stroke: "#334155", "stroke-width": 1.5 });
    ctx.line({ x1: 420, y1: 145, x2: 540, y2: 155, stroke: "#334155", "stroke-width": 1.5 });
    ctx.text({ x: 230, y: 160, "font-size": 11, "font-weight": "bold", fill: "#64748b" }, "骨基底穩定端");

    // 2. 切口線與牽引微創箭頭
    if (u < 0.35) {
      const p1 = u / 0.35;
      ctx.line({ x1: 290, y1: 110, x2: 510, y2: 110, stroke: PALETTE.ok, "stroke-width": 2.5, "stroke-dasharray": "6 4" });
      ctx.text({ x: 400, y: 100, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: PALETTE.ok }, incLabel + " (微創黏膜切開)");

      const spread = p1 * 14;
      ctx.line({ x1: 340, y1: 110 - spread, x2: 340, y2: 110 - spread - 10, stroke: "#38bdf8", "stroke-width": 2 });
      ctx.line({ x1: 460, y1: 110 + spread, x2: 460, y2: 110 + spread + 10, stroke: "#38bdf8", "stroke-width": 2 });
      ctx.text({ x: 400, y: 135, "text-anchor": "middle", "font-size": 11, fill: "#93c5fd", opacity: p1 }, "骨膜下微創剝離顯露");
    }

    // 3. 截骨位移計算（注入物理質量減速滑移）
    let slideX = 0;
    let slideY = 0;
    const maxSlide = shiftMm * 3.5;
    if (u >= 0.35 && u < 0.70) {
      const rawP2 = (u - 0.35) / 0.35;
      const p2 = ctx.motion ? ctx.motion.easeOutCubic(rawP2) : rawP2;
      slideX = p2 * maxSlide;
      slideY = p2 * (maxSlide * 0.3);
    } else if (u >= 0.70) {
      slideX = maxSlide;
      slideY = maxSlide * 0.3;
    }

    const chinOriginX = 220 + slideX;
    const chinOriginY = 240 + slideY;
    ctx.path({
      d: "M " + chinOriginX + " " + chinOriginY + " Q " + (chinOriginX + 180) + " " + (chinOriginY - 15) + " " + (chinOriginX + 340) + " " + chinOriginY + " Q " + (chinOriginX + 310) + " " + (chinOriginY + 75) + " " + (chinOriginX + 170) + " " + (chinOriginY + 85) + " Q " + (chinOriginX + 30) + " " + (chinOriginY + 75) + " " + chinOriginX + " " + chinOriginY + " Z",
      fill: "#334155",
      stroke: "#60a5fa",
      "stroke-width": 2.5
    });
    ctx.text({ x: chinOriginX + 170, y: chinOriginY + 50, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#ffffff" }, boneLabel + (u >= 0.35 ? " (滑移重塑)" : ""));

    ctx.line({ x1: 210, y1: 232, x2: 570, y2: 232, stroke: "#f43f5e", "stroke-width": 2, "stroke-dasharray": "4 3" });
    if (u < 0.35) {
      ctx.text({ x: 595, y: 236, "font-size": 11, "font-weight": "bold", fill: "#fb7185" }, "超音波截骨線");
    } else if (u >= 0.70) {
      // 截骨癒合交界面金色癒合微光
      ctx.rect({ x: 230, y: 228, width: 320, height: 8, rx: 4, fill: "url(#grad-healing-glow)", opacity: 0.85 });
    }

    // 4. 重要神經路徑與安全保護光暈
    const nerveOriginX = 295;
    const nerveOriginY = 195;
    ctx.circle({ cx: nerveOriginX, cy: nerveOriginY, r: 7, fill: "#0f172a", stroke: "#fbbf24", "stroke-width": 2 });
    ctx.text({ x: nerveOriginX - 12, y: nerveOriginY + 4, "text-anchor": "end", "font-size": 10, "font-weight": "bold", fill: "#fde68a" }, "頦神經孔");

    const nerveEndX = 390 + slideX * 0.35;
    const nerveEndY = 270 + slideY * 0.35;

    if (isProtected) {
      const glowPulse = ctx.motion ? (0.35 + 0.25 * (ctx.motion.breathing(u, 2.5, 0.3) - 1.0)) : (0.35 + 0.25 * Math.sin(u * 6.28));
      ctx.path({
        d: "M " + nerveOriginX + " " + nerveOriginY + " Q " + (nerveOriginX + 40) + " " + (nerveOriginY + 45) + " " + nerveEndX + " " + nerveEndY,
        fill: "none",
        stroke: "#38bdf8",
        "stroke-width": 10,
        opacity: clampNumber(glowPulse, 0.2, 0.8)
      });
    }

    ctx.path({
      d: "M " + nerveOriginX + " " + nerveOriginY + " Q " + (nerveOriginX + 40) + " " + (nerveOriginY + 45) + " " + nerveEndX + " " + nerveEndY,
      fill: "none",
      stroke: "#facc15",
      "stroke-width": 3.5
    });
    ctx.circle({ cx: nerveEndX, cy: nerveEndY, r: 4, fill: "#facc15" });
    ctx.text({ x: nerveEndX + 10, y: nerveEndY + 4, "font-size": 11, "font-weight": "bold", fill: "#fef08a" }, nerveLabel + (isProtected ? " (安全無張力)" : ""));

    // 5. 剛性內部固定
    if (u >= 0.70) {
      const p3 = (u - 0.70) / 0.30;
      const plateFade = Math.min(1.0, p3 * 2.0);

      const plateX1 = chinOriginX + 110;
      const plateX2 = chinOriginX + 230;
      const plateYTop = 205;
      const plateYBottom = chinOriginY + 25;

      ctx.rect({
        x: plateX1 - 12,
        y: plateYTop,
        width: 24,
        height: plateYBottom - plateYTop + 14,
        rx: 5,
        fill: "#94a3b8",
        stroke: "#e2e8f0",
        "stroke-width": 1.5,
        opacity: plateFade
      });
      ctx.rect({
        x: plateX2 - 12,
        y: plateYTop,
        width: 24,
        height: plateYBottom - plateYTop + 14,
        rx: 5,
        fill: "#94a3b8",
        stroke: "#e2e8f0",
        "stroke-width": 1.5,
        opacity: plateFade
      });

      const screwCoords = [
        [plateX1, plateYTop + 8],
        [plateX1, plateYBottom + 6],
        [plateX2, plateYTop + 8],
        [plateX2, plateYBottom + 6]
      ];

      for (let s = 0; s < screwCoords.length; s++) {
        const scx = screwCoords[s][0];
        const scy = screwCoords[s][1];
        ctx.circle({ cx: scx, cy: scy, r: 5, fill: "#f8fafc", stroke: "#475569", "stroke-width": 1.2, opacity: plateFade });
        ctx.line({ x1: scx - 3, y1: scy, x2: scx + 3, y2: scy, stroke: "#334155", "stroke-width": 1.2, opacity: plateFade });
        ctx.line({ x1: scx, y1: scy - 3, x2: scx, y2: scy + 3, stroke: "#334155", "stroke-width": 1.2, opacity: plateFade });
      }

      ctx.rect({ x: 300, y: 320, width: 200, height: 32, rx: 6, fill: "#064e3b", stroke: PALETTE.ok, "stroke-width": 1.8, opacity: plateFade });
      ctx.circle({ cx: 322, cy: 336, r: 7, fill: PALETTE.ok, opacity: plateFade });
      ctx.text({ x: 338, y: 341, "font-size": 13, "font-weight": "bold", fill: "#ecfdf5", opacity: plateFade }, "剛性固定：自體骨整合癒合");
    }

    drawStepPills(ctx, params.step_labels, u);
  }


  // 註冊表
  // Phase 35-02：6 大基層專科器官病理機轉（organ_system 白名單與 src/visual/blueprints.py 完全一致）
  const PATHO_ORGAN_SYSTEMS = [
    "respiratory_mucosa", "vascular_metabolic", "gi_tract", "skin_barrier", "joint_spine", "uro_pelvic",
    "dental_oral", "tcm_meridian", "endocrine_receptor", "ophthalmic_retina", "ophthalmic_anterior",
    "ent_airway", "uro_genital", "dental_periodontal", "tcm_special_acup"
  ];

  // 連續平滑函式：所有動畫皆為 u 的連續函式（無階躍、無取模環繞），確保相鄰影格位移有界
  function pmSmooth(x) {
    const c = Math.max(0, Math.min(1, x));
    return c * c * (3 - 2 * c);
  }

  function pmRange(u, a, b) {
    return pmSmooth((u - a) / (b - a));
  }

  function pmStageText(u) {
    if (u < 0.35) return "致病因子入侵";
    if (u < 0.70) return "局部組織發炎";
    return "屏障逐步修復";
  }

  function pmDrawFrame(ctx, p) {
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });
    ctx.text({ x: 50, y: 56, "font-size": 13, "font-weight": "bold", fill: "#94a3b8" }, "【器官病理機轉】");
    const chips = [
      [240, 130, p.organ_label, "#93c5fd", "#334155"],
      [382, 112, p.trigger_label, "#fca5a5", "#4c1d1d"],
      [506, 112, p.lesion_label, "#fde68a", "#3f3a1d"],
      [630, 120, p.defense_label, "#86efac", "#1e3a2f"]
    ];
    chips.forEach(function (c) {
      ctx.rect({ x: c[0], y: 42, width: c[1], height: 22, rx: 4, fill: c[4], stroke: "#64748b", "stroke-width": 1.5 });
      ctx.text({ x: c[0] + c[1] / 2, y: 57, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: c[3] }, c[2] || "");
    });

    // 疾病解剖焦點與病灶定位標註卡
    if (p.organ_label) {
      ctx.rect({ x: 50, y: 78, width: 140, height: 24, rx: 6, fill: "#0f172a", stroke: "#38bdf8", "stroke-width": 1.5 });
      ctx.circle({ cx: 64, cy: 90, r: 4, fill: "#38bdf8" });
      ctx.text({ x: 74, y: 94, "font-size": 11, "font-weight": "bold", fill: "#e0f2fe" }, p.organ_label);
    }
    if (p.lesion_label) {
      ctx.rect({ x: 200, y: 78, width: 140, height: 24, rx: 6, fill: "#0f172a", stroke: "#ef4444", "stroke-width": 1.5 });
      ctx.circle({ cx: 214, cy: 90, r: 4, fill: "#ef4444" });
      ctx.text({ x: 224, y: 94, "font-size": 11, "font-weight": "bold", fill: "#fee2e2" }, p.lesion_label);
    }
  }

  // 右側微觀機轉面板（x 535..745, y 85..345）：細胞群、病灶點與修復環（注入活體微律動與發炎同心漣漪）
  function pmDrawMicro(ctx, env, p) {
    ctx.rect({ x: 535, y: 85, width: 210, height: 260, rx: 12, fill: "#0f172a", stroke: "#334155", "stroke-width": 1.5 });
    ctx.text({ x: 640, y: 106, "text-anchor": "middle", "font-size": 13, "font-weight": "bold", fill: "#cbd5e1" }, "微觀機轉");
    ctx.circle({ cx: 640, cy: 205, r: 70, fill: "#1e293b", stroke: "#475569", "stroke-width": 1.5 });

    // 細胞群呼吸微律動
    const cPulse = ctx.motion ? ctx.motion.breathing(env.u, 2.0, 0.05) : 1.0;
    const cells = [[606, 184], [674, 184], [640, 212], [606, 240], [674, 240]];
    cells.forEach(function (c) {
      ctx.circle({ cx: c[0], cy: c[1], r: 18 * cPulse, fill: PALETTE.pale, opacity: 0.35 + 0.25 * (1 - env.lvl) });
      ctx.circle({ cx: c[0], cy: c[1], r: 6 * cPulse, fill: PALETTE.skin, opacity: 0.8 });
    });
    for (let k = 0; k < 8; k++) {
      const a = k * Math.PI / 4 + 0.3;
      ctx.circle({
        cx: 640 + 46 * Math.cos(a),
        cy: 205 + 46 * Math.sin(a),
        r: 2.5 + 2.5 * env.lvl,
        fill: PALETTE.blood,
        opacity: Math.min(1, env.lvl * env.amp * 1.3)
      });
    }

    // 發炎紅腫同心擴散光波
    if (env.lvl > 0.15 && ctx.motion) {
      const rip = ctx.motion.ripple(env.u, 0, 60);
      ctx.circle({
        cx: 640, cy: 205, r: 15 + rip.radius, fill: "none",
        stroke: PALETTE.warn, "stroke-width": 2, opacity: clampNumber(rip.opacity * env.lvl, 0, 0.8)
      });
    }

    ctx.circle({
      cx: 640, cy: 205, r: 30 + 26 * env.lvl, fill: "none",
      stroke: ctx.palette(p.accent_fill, PALETTE.warn), "stroke-width": 2.5, opacity: 0.4 + 0.5 * env.lvl
    });
    // 屏障修復環注入金色光暈
    if (env.rep > 0.2) {
      ctx.circle({ cx: 640, cy: 205, r: 58, fill: "url(#grad-healing-glow)", opacity: 0.45 * env.rep });
    }
    ctx.circle({ cx: 640, cy: 205, r: 58, fill: "none", stroke: PALETTE.ok, "stroke-width": 3, opacity: env.rep });
    ctx.text({ x: 640, y: 318, "text-anchor": "middle", "font-size": 13, fill: "#e2e8f0" }, pmStageText(env.u));
  }

  // 呼吸道黏膜：管腔切面、纖毛上皮、病原微粒與黏膜腫脹（注入 2.5D 黏膜發炎透光漸層）
  function pmRespiratory(ctx, env) {
    const wt = 20 + 26 * env.lvl;
    ctx.rect({ x: 70, y: 150, width: 430, height: 130, rx: 10, fill: PALETTE.pale, opacity: 0.9 });
    ctx.rect({ x: 70, y: 150, width: 430, height: 130, rx: 10, fill: "url(#grad-mucosa-inflamed)", opacity: env.lvl * 0.75 });
    ctx.rect({ x: 70, y: 150, width: 430, height: 130, rx: 10, fill: PALETTE.ok, opacity: env.rep * 0.25 });
    ctx.rect({ x: 70, y: 150 + wt, width: 430, height: 130 - 2 * wt, fill: "#0b1324" });
    const yt = 150 + wt;
    const yb = 280 - wt;
    // 纖毛以單一 path 元素繪製（避免大量相同小元素在影格間被錯誤配對）
    let cilia = "";
    for (let i = 0; i < 22; i++) {
      const x = 90 + i * 18.5;
      const wave = Math.sin(env.u * Math.PI * 8 + i * 0.7) * 3;
      cilia += "M" + x.toFixed(2) + " " + yt.toFixed(2) + " L" + (x + wave).toFixed(2) + " " + (yt + 8).toFixed(2);
      cilia += "M" + x.toFixed(2) + " " + yb.toFixed(2) + " L" + (x - wave).toFixed(2) + " " + (yb - 8).toFixed(2);
    }
    ctx.path({ d: cilia, fill: "none", stroke: "#7dd3fc", "stroke-width": 1.6, opacity: 0.4 + 0.4 * (1 - env.lvl) });
    for (let i = 0; i < 6; i++) {
      const y = 215 + (i % 2 === 0 ? -12 : 12) + (i - 2.5) * 1.5;
      ctx.circle({
        cx: 78 + env.inv * (60 + i * 46), cy: y, r: 4, fill: PALETTE.warn,
        opacity: Math.min(1, env.inv * 2) * (1 - 0.75 * env.rep)
      });
    }
  }

  // 三高與代謝：動脈管壁剖面、動脈粥狀斑塊、尿酸結晶與血球流動
  function pmVascular(ctx, env) {
    ctx.rect({ x: 70, y: 150, width: 430, height: 130, rx: 40, fill: PALETTE.pale, opacity: 0.9 });
    ctx.rect({ x: 70, y: 150, width: 430, height: 130, rx: 40, fill: PALETTE.blood, opacity: env.lvl * 0.35 });
    ctx.rect({ x: 70, y: 150, width: 430, height: 130, rx: 40, fill: PALETTE.ok, opacity: env.rep * 0.2 });
    ctx.rect({ x: 90, y: 172, width: 390, height: 86, rx: 30, fill: "#0b1324" });
    const ph = 36 * env.lvl;
    ctx.path({ d: "M220 172 Q300 " + (172 + 2 * ph) + " 380 172 Z", fill: PALETTE.oil, opacity: 0.95 });
    [[255, 190], [300, 196], [345, 189]].forEach(function (c) {
      const x = c[0];
      const y = c[1];
      ctx.polygon({
        points: x + "," + (y - 4) + " " + (x + 4) + "," + y + " " + x + "," + (y + 4) + " " + (x - 4) + "," + y,
        fill: "#e2e8f0", opacity: env.lvl * (1 - 0.6 * env.rep)
      });
    });
    for (let i = 0; i < 7; i++) {
      const drift = Math.sin(env.u * Math.PI * 2 + i * 1.3) * 6 * (1 - 0.5 * env.lvl);
      ctx.circle({ cx: 120 + i * 52 + drift, cy: 232 + (i % 2 === 0 ? -8 : 0), r: 6, fill: PALETTE.blood, opacity: 0.85 });
    }
  }

  // 胃腸肝膽：食道括約肌、胃腔、胃酸逆流與黏膜潰瘍／保護膜修復
  function pmGI(ctx, env) {
    ctx.rect({ x: 150, y: 90, width: 40, height: 120, rx: 8, fill: PALETTE.pale, opacity: 0.9 });
    ctx.rect({ x: 160, y: 90, width: 20, height: 118, fill: "#0b1324" });
    ctx.rect({ x: 140 + 11 * env.lvl, y: 196, width: 60 - 22 * env.lvl, height: 16, rx: 6, fill: PALETTE.accent });
    ctx.ellipse({ cx: 330, cy: 250, rx: 150, ry: 95, fill: PALETTE.pale, opacity: 0.9, stroke: "#fb7185", "stroke-width": 2 });
    ctx.ellipse({ cx: 330, cy: 250, rx: 150, ry: 95, fill: PALETTE.blood, opacity: env.lvl * 0.35 });
    ctx.ellipse({ cx: 330, cy: 250, rx: 138, ry: 84, fill: "#0b1324" });
    ctx.path({
      d: "M196 236 Q330 " + (226 - 6 * env.lvl) + " 464 236 Q330 330 196 236 Z",
      fill: PALETTE.warn, opacity: 0.35 * env.amp
    });
    for (let i = 0; i < 5; i++) {
      const r = pmRange(env.u, 0.05 + 0.04 * i, 0.5 + 0.04 * i) * env.amp;
      ctx.circle({
        cx: 240 + (170 - 240) * r + i * 2, cy: 230 + (150 - 230) * r, r: 3, fill: PALETTE.warn,
        opacity: Math.min(1, env.lvl * 2) * (1 - env.rep)
      });
    }
    ctx.ellipse({ cx: 240, cy: 300, rx: 3 + 13 * env.lvl, ry: 2 + 8 * env.lvl, fill: PALETTE.blood, opacity: 0.9 });
    ctx.ellipse({ cx: 240, cy: 300, rx: 4 + 12 * env.rep, ry: 3 + 7 * env.rep, fill: PALETTE.gel, opacity: env.rep * 0.8 });
    ctx.ellipse({ cx: 330, cy: 250, rx: 130, ry: 78, fill: "none", stroke: PALETTE.gel, "stroke-width": 3, opacity: env.rep * 0.7 });
  }

  // 皮膚科：表皮角質磚牆、真皮毛囊皮脂腺、神經與水泡、過敏原或黴菌穿透
  function pmSkin(ctx, env) {
    const gap = 2 + 6 * env.lvl;
    for (let i = 0; i < 14; i++) {
      ctx.rect({ x: 70 + i * 30.7, y: 150, width: 30.7 - gap, height: 22, fill: PALETTE.skin, stroke: "#c79a7d", "stroke-width": 0.8 });
    }
    ctx.rect({ x: 70, y: 150, width: 430, height: 22, fill: PALETTE.ok, opacity: env.rep * 0.35 });
    ctx.rect({ x: 70, y: 172, width: 430, height: 30, fill: "#fbe7d6", opacity: 0.9 });
    ctx.rect({ x: 70, y: 202, width: 430, height: 88, fill: "#e8c9a8", opacity: 0.9 });
    ctx.rect({ x: 292, y: 202, width: 16, height: 62, fill: "#64748b", opacity: 0.7 });
    ctx.circle({ cx: 278, cy: 228, r: 10, fill: PALETTE.oil });
    ctx.circle({ cx: 322, cy: 228, r: 10, fill: PALETTE.oil });
    ctx.circle({ cx: 300, cy: 250, r: 6 + 18 * env.lvl, fill: PALETTE.blood, opacity: env.lvl * 0.5 });
    ctx.ellipse({ cx: 400, cy: 220, rx: 4 + 14 * env.lvl, ry: 3 + 10 * env.lvl, fill: PALETTE.gel, opacity: env.lvl * 0.8, stroke: PALETTE.ok, "stroke-width": 1.2 });
    let nd = "M70 282";
    for (let x = 88; x <= 500; x += 18) {
      nd += " L" + x + " " + (282 + 3 * Math.sin(x / 10 + env.u * Math.PI * 2)).toFixed(2);
    }
    ctx.path({ d: nd, fill: "none", stroke: "#fbbf24", "stroke-width": 2 });
    for (let i = 0; i < 6; i++) {
      const sx = 100 + i * 70;
      const tx = 240 + i * 24;
      ctx.circle({
        cx: sx + (tx - sx) * env.inv, cy: 118 + env.inv * (40 + i * 2), r: 4, fill: PALETTE.warn,
        opacity: Math.min(1, env.inv * 2) * (1 - 0.7 * env.rep)
      });
    }
  }

  // 骨科復健：關節軟骨、滑液囊、肌腱韌帶、骨端與負荷壓迫
  function pmJoint(ctx, env) {
    const thick = 56 - 30 * env.lvl;
    ctx.rect({ x: 160, y: 102, width: 290, height: 46, rx: 22, fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.5 });
    ctx.rect({ x: 190, y: 148, width: 230, height: thick, fill: "#fef3c7" });
    ctx.rect({ x: 190, y: 148, width: 230, height: thick, fill: PALETTE.ok, opacity: env.rep * 0.4 });
    ctx.rect({ x: 160, y: 148 + thick, width: 290, height: 60, rx: 22, fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.5 });
    ctx.ellipse({ cx: 305, cy: 148 + thick / 2, rx: 152, ry: thick / 2 + 10, fill: PALETTE.gel, opacity: 0.18, stroke: PALETTE.gel, "stroke-width": 1.5 });
    ctx.ellipse({ cx: 305, cy: 148 + thick / 2, rx: 152, ry: thick / 2 + 10, fill: PALETTE.blood, opacity: env.lvl * 0.5 });
    ctx.line({ x1: 185, y1: 148, x2: 172, y2: 300, stroke: "#e2e8f0", "stroke-width": 4, opacity: 0.7 });
    ctx.line({ x1: 425, y1: 148, x2: 438, y2: 300, stroke: "#e2e8f0", "stroke-width": 4, opacity: 0.7 });
    ctx.polygon({ points: "305,96 296,84 314,84", fill: PALETTE.warn, opacity: env.inv * (1 - 0.6 * env.rep) });
  }

  // 泌尿婦產：膀胱、尿道、前列腺環、逆行感染與沖刷舒緩
  function pmUro(ctx, env) {
    ctx.ellipse({ cx: 300, cy: 165, rx: 130, ry: 62, fill: PALETTE.pale, opacity: 0.9 });
    ctx.ellipse({ cx: 300, cy: 165, rx: 130, ry: 62, fill: PALETTE.blood, opacity: env.lvl * 0.45 });
    ctx.ellipse({ cx: 300, cy: 165, rx: 116, ry: 50, fill: "#0b1324" });
    ctx.rect({ x: 290, y: 225, width: 20, height: 80, fill: PALETTE.pale, opacity: 0.9 });
    ctx.rect({ x: 290, y: 225, width: 20, height: 80, fill: PALETTE.blood, opacity: env.lvl * 0.45 });
    const w = 12 - 6 * env.lvl;
    ctx.rect({ x: 300 - w / 2, y: 225, width: w, height: 80, fill: "#0b1324" });
    ctx.circle({ cx: 300, cy: 262, r: 24 + 10 * env.lvl, fill: "none", stroke: PALETTE.fat, "stroke-width": 7, opacity: 0.85 });
    for (let i = 0; i < 6; i++) {
      ctx.circle({
        cx: 300 + (i - 2.5) * 6, cy: 300 - env.inv * (60 + i * 3), r: 3.5, fill: PALETTE.warn,
        opacity: Math.min(1, env.inv * 2) * (1 - 0.7 * env.rep)
      });
    }
    [240, 262, 284].forEach(function (y) {
      ctx.line({ x1: 300, y1: y, x2: 300, y2: y + 14, stroke: PALETTE.ok, "stroke-width": 2, opacity: env.rep });
    });
  }

  // 牙科口腔：牙釉質、牙本質、髓腔神經、齲蝕與樹脂修復
  function pmDental(ctx, env) {
    ctx.path({
      d: "M 220 130 C 240 100 360 100 380 130 C 400 160 380 230 360 290 C 350 320 330 330 320 300 C 310 260 300 240 300 240 C 300 240 290 260 280 300 C 270 330 250 320 240 290 C 220 230 200 160 220 130 Z",
      fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 2
    });
    ctx.path({
      d: "M 170 230 C 220 250 260 240 300 248 C 340 240 380 250 430 230 L 430 320 L 170 320 Z",
      fill: PALETTE.skin, opacity: 0.85
    });
    ctx.path({
      d: "M 270 170 C 280 150 320 150 330 170 C 340 190 335 240 325 285 C 320 260 315 220 300 210 C 285 220 280 260 275 285 C 265 240 260 190 270 170 Z",
      fill: PALETTE.blood, opacity: 0.85
    });
    if (env.lvl > 0.05) {
      const erosionD = 12 + 28 * env.lvl;
      ctx.ellipse({
        cx: 300, cy: 112 + 10 * env.lvl, rx: erosionD, ry: erosionD * 0.65,
        fill: "#1e293b", opacity: Math.min(1, env.lvl * 1.5)
      });
      for (let i = 0; i < 4; i++) {
        const py = 120 + i * 10 * env.lvl;
        ctx.circle({ cx: 295 + (i % 2 === 0 ? -6 : 6), cy: py, r: 2.5, fill: PALETTE.warn, opacity: env.lvl });
      }
    }
    if (env.rep > 0.05) {
      ctx.ellipse({
        cx: 300, cy: 118, rx: 22, ry: 10,
        fill: PALETTE.gel, opacity: env.rep * 0.9, stroke: PALETTE.ok, "stroke-width": 1.5
      });
      ctx.circle({ cx: 300, cy: 118, r: 32, fill: "none", stroke: "#38bdf8", "stroke-width": 2, opacity: env.rep * 0.6 });
    }
  }

  // 中醫經絡：經脈循行、穴位結點、氣滯凝阻與金針導引
  function pmTCM(ctx, env) {
    ctx.path({
      d: "M 300 90 Q 250 170 300 230 T 300 330",
      fill: "none", stroke: "#38bdf8", "stroke-width": 4, opacity: 0.5 + 0.4 * env.rep
    });
    ctx.path({ d: "M 250 170 Q 210 200 200 270", fill: "none", stroke: "#38bdf8", "stroke-width": 2, opacity: 0.35 });
    ctx.path({ d: "M 350 170 Q 390 200 400 270", fill: "none", stroke: "#38bdf8", "stroke-width": 2, opacity: 0.35 });
    const acupoints = [
      { x: 300, y: 130 },
      { x: 275, y: 200 },
      { x: 300, y: 290 }
    ];
    for (let a = 0; a < acupoints.length; a++) {
      const pt = acupoints[a];
      ctx.circle({ cx: pt.x, cy: pt.y, r: 8, fill: "#0f172a", stroke: "#38bdf8", "stroke-width": 2 });
      ctx.circle({ cx: pt.x, cy: pt.y, r: 4, fill: PALETTE.gel, opacity: 0.8 });
    }
    if (env.lvl > 0.05) {
      ctx.circle({ cx: 275, cy: 200, r: 16 + 24 * env.lvl, fill: "#7f1d1d", opacity: env.lvl * 0.75 });
      ctx.circle({ cx: 275, cy: 200, r: 28 + 12 * env.lvl, fill: "none", stroke: PALETTE.warn, "stroke-width": 2, "stroke-dasharray": "4 4", opacity: env.lvl });
    }
    if (env.rep > 0.05) {
      ctx.line({ x1: 220, y1: 140, x2: 272, y2: 198, stroke: "#facc15", "stroke-width": 2.5, "stroke-linecap": "round", opacity: env.rep });
      ctx.circle({ cx: 275, cy: 200, r: 20 + 20 * (1 - env.rep), fill: "none", stroke: "#facc15", "stroke-width": 2, opacity: env.rep * 0.8 });
      for (let w = 0; w < 3; w++) {
        const wy = 230 + w * 35;
        ctx.line({ x1: 290, y1: wy, x2: 310, y2: wy, stroke: PALETTE.ok, "stroke-width": 3, "stroke-linecap": "round", opacity: env.rep * 0.9 });
      }
    }
  }

  // 內分泌代謝：受體結合位點、游離分子、阻抗屏障與敏感化修復
  function pmEndocrine(ctx, env) {
    ctx.rect({ x: 120, y: 220, width: 360, height: 18, rx: 6, fill: "#334155", stroke: "#64748b", "stroke-width": 1.5 });
    ctx.rect({ x: 120, y: 242, width: 360, height: 70, rx: 8, fill: "#1e293b" });
    const receptorXs = [200, 300, 400];
    for (let r = 0; r < receptorXs.length; r++) {
      const rx = receptorXs[r];
      ctx.path({
        d: "M " + (rx - 14) + " 195 L " + (rx - 10) + " 220 L " + (rx + 10) + " 220 L " + (rx + 14) + " 195 Z",
        fill: PALETTE.accent, stroke: "#93c5fd", "stroke-width": 1.5
      });
    }
    for (let m = 0; m < 6; m++) {
      const mx = 170 + m * 45;
      const my = 145 + 25 * Math.sin(m * 1.4);
      ctx.circle({ cx: mx, cy: my, r: 6, fill: PALETTE.fat, stroke: "#fef08a", "stroke-width": 1.5 });
    }
    if (env.lvl > 0.05) {
      ctx.rect({
        x: 150, y: 210, width: 300, height: 14, rx: 4,
        fill: PALETTE.warn, opacity: env.lvl * 0.75, stroke: "#dc2626", "stroke-width": 1
      });
      ctx.line({ x1: 290, y1: 180, x2: 310, y2: 200, stroke: PALETTE.warn, "stroke-width": 3 });
      ctx.line({ x1: 310, y1: 180, x2: 290, y2: 200, stroke: PALETTE.warn, "stroke-width": 3 });
    }
    if (env.rep > 0.05) {
      for (let r = 0; r < receptorXs.length; r++) {
        const rx = receptorXs[r];
        ctx.circle({ cx: rx, cy: 208, r: 5, fill: PALETTE.ok, opacity: env.rep });
        ctx.circle({ cx: rx, cy: 265, r: 5, fill: PALETTE.gel, opacity: env.rep * 0.85 });
      }
      ctx.rect({ x: 120, y: 220, width: 360, height: 18, rx: 6, fill: PALETTE.ok, opacity: env.rep * 0.35 });
    }
  }

  // 口咽扁桃腺解剖：軟顎懸雍垂、雙側扁桃腺隱窩、充血腫大化膿斑與咽部氣道
  function pmPharynxTonsil(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    ctx.path({
      d: "M 100 130 Q 280 100 460 130 L 460 320 Q 280 340 100 320 Z",
      fill: "#111827", stroke: "#1f2937", "stroke-width": 1
    });
    if (env.lvl > 0.05) {
      ctx.path({
        d: "M 180 150 Q 280 135 380 150 M 160 180 Q 280 165 400 180 M 190 220 Q 280 210 370 220",
        fill: "none", stroke: PALETTE.blood, "stroke-width": 1.2, opacity: env.lvl * 0.7
      });
    }

    ctx.path({
      d: "M 70 110 Q 170 145 250 145 C 260 145 264 175 272 185 C 276 190 284 190 288 185 C 296 175 300 145 310 145 Q 390 145 490 110 L 490 100 L 70 100 Z",
      fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.5
    });

    const uvulaShift = Math.sin(env.u * Math.PI * 4) * 2;
    ctx.ellipse({
      cx: 280 + uvulaShift, cy: 182, rx: 10, ry: 16,
      fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.2
    });
    if (env.lvl > 0.05) {
      ctx.ellipse({
        cx: 280 + uvulaShift, cy: 182, rx: 10, ry: 16,
        fill: PALETTE.blood, opacity: env.lvl * 0.55
      });
    }

    ctx.path({
      d: "M 70 340 Q 280 285 490 340 L 490 350 L 70 350 Z",
      fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.5
    });
    const tongueDots = [170, 225, 280, 335, 390];
    for (let t = 0; t < tongueDots.length; t++) {
      ctx.circle({ cx: tongueDots[t], cy: 318, r: 2, fill: PALETTE.skin, opacity: 0.6 });
    }

    const expandX = 18 * env.lvl;
    const rX = 26 + 18 * env.lvl;
    const rY = 34 + 14 * env.lvl;
    const leftCX = 160 + expandX;
    const rightCX = 400 - expandX;
    const tonsilCY = 225;

    ctx.ellipse({ cx: leftCX, cy: tonsilCY, rx: rX, ry: rY, fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 2 });
    ctx.ellipse({ cx: leftCX, cy: tonsilCY, rx: rX, ry: rY, fill: PALETTE.blood, opacity: 0.25 + 0.65 * env.lvl });
    ctx.ellipse({ cx: rightCX, cy: tonsilCY, rx: rX, ry: rY, fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 2 });
    ctx.ellipse({ cx: rightCX, cy: tonsilCY, rx: rX, ry: rY, fill: PALETTE.blood, opacity: 0.25 + 0.65 * env.lvl });

    ctx.path({
      d: "M " + (leftCX - 8) + " " + (tonsilCY - 20) + " Q " + (leftCX + 6) + " " + (tonsilCY - 5) + " " + (leftCX - 6) + " " + (tonsilCY + 18) +
         " M " + (leftCX + 4) + " " + (tonsilCY - 16) + " Q " + (leftCX + 14) + " " + tonsilCY + " " + (leftCX + 6) + " " + (tonsilCY + 20),
      fill: "none", stroke: "#450a0a", "stroke-width": 1.5, opacity: 0.7
    });
    ctx.path({
      d: "M " + (rightCX + 8) + " " + (tonsilCY - 20) + " Q " + (rightCX - 6) + " " + (tonsilCY - 5) + " " + (rightCX + 6) + " " + (tonsilCY + 18) +
         " M " + (rightCX - 4) + " " + (tonsilCY - 16) + " Q " + (rightCX - 14) + " " + tonsilCY + " " + (rightCX - 6) + " " + (tonsilCY + 20),
      fill: "none", stroke: "#450a0a", "stroke-width": 1.5, opacity: 0.7
    });

    if (env.lvl > 0.08) {
      const pusSpots = [
        { x: leftCX - 4, y: tonsilCY - 14 },
        { x: leftCX + 8, y: tonsilCY - 4 },
        { x: leftCX - 2, y: tonsilCY + 8 },
        { x: leftCX + 10, y: tonsilCY + 18 },
        { x: rightCX + 4, y: tonsilCY - 14 },
        { x: rightCX - 8, y: tonsilCY - 4 },
        { x: rightCX + 2, y: tonsilCY + 8 },
        { x: rightCX - 10, y: tonsilCY + 18 }
      ];
      for (let s = 0; s < pusSpots.length; s++) {
        const spot = pusSpots[s];
        ctx.circle({ cx: spot.x, cy: spot.y, r: 3 + 2.5 * env.lvl, fill: "#fef08a", stroke: "#fef9c3", "stroke-width": 1, opacity: env.lvl * 0.95 });
      }
    }

    for (let b = 0; b < 6; b++) {
      const bx = 110 + env.inv * (130 + b * 22);
      const by = 160 + b * 22 + Math.sin(env.u * 8 + b) * 6;
      ctx.circle({
        cx: bx, cy: by, r: 3.5, fill: PALETTE.warn,
        opacity: Math.min(1, env.inv * 2) * (1 - 0.75 * env.rep)
      });
    }

    if (env.rep > 0.05) {
      ctx.ellipse({ cx: leftCX, cy: tonsilCY, rx: rX + 4, ry: rY + 4, fill: "none", stroke: PALETTE.ok, "stroke-width": 2, opacity: env.rep * 0.8 });
      ctx.ellipse({ cx: rightCX, cy: tonsilCY, rx: rX + 4, ry: rY + 4, fill: "none", stroke: PALETTE.ok, "stroke-width": 2, opacity: env.rep * 0.8 });
      ctx.line({ x1: 280, y1: 195, x2: 280, y2: 280, stroke: "#38bdf8", "stroke-width": 3, "stroke-dasharray": "6 4", opacity: env.rep * 0.85 });
    }

    ctx.text({ x: 280, y: 130, "text-anchor": "middle", "font-size": 11, fill: "#94a3b8" }, "軟顎懸雍垂");
    ctx.text({ x: leftCX, y: tonsilCY + rY + 16, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fca5a5" }, "左扁桃腺隱窩");
    ctx.text({ x: rightCX, y: tonsilCY + rY + 16, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fca5a5" }, "右扁桃腺隱窩");
    ctx.text({ x: 280, y: 338, "text-anchor": "middle", "font-size": 11, fill: "#94a3b8" }, "舌根後咽腔");
  }

  // 頸椎與頸深筋膜解剖：頸椎四節骨體椎間盤、棘突骨板、深層肌筋膜痙攣拘急與激痛點
  function pmCervicalSpineFascia(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });

    const vY = [130, 175, 220, 265];
    const vLabels = ["頸椎三", "頸椎四", "頸椎五", "頸椎六"];
    for (let i = 0; i < 4; i++) {
      const y = vY[i];
      ctx.rect({ x: 120, y: y, width: 68, height: 32, rx: 6, fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.5 });
      ctx.rect({ x: 126, y: y + 5, width: 56, height: 22, rx: 4, fill: "#e2e8f0", opacity: 0.6 });
      ctx.text({ x: 154, y: y + 21, "text-anchor": "middle", "font-size": 10, fill: "#475569" }, vLabels[i]);

      ctx.path({
        d: "M 188 " + (y + 6) + " L 235 " + (y + 16) + " L 188 " + (y + 26) + " Z",
        fill: PALETTE.pale, stroke: "#94a3b8", "stroke-width": 1.5
      });

      if (i < 3) {
        ctx.rect({
          x: 126, y: y + 32, width: 56, height: 11, rx: 3,
          fill: "#38bdf8", opacity: 0.5 + 0.3 * (1 - env.lvl)
        });
      }
    }

    ctx.path({
      d: "M 235 130 C 242 180 242 240 235 295",
      fill: "none", stroke: "#94a3b8", "stroke-width": 3, "stroke-dasharray": "6 3"
    });

    const spasmOffset = Math.sin(env.u * Math.PI * 6) * 4 * env.lvl;
    const fiberColor = env.lvl > 0.1 ? "#7f1d1d" : "#334155";
    ctx.rect({ x: 255, y: 125, width: 215, height: 180, rx: 12, fill: fiberColor, opacity: 0.35 + 0.45 * env.lvl });

    for (let f = 0; f < 5; f++) {
      const fy = 145 + f * 32;
      const wave = env.lvl > 0.05 ? Math.sin((f + env.u * 3) * Math.PI) * (8 + 12 * env.lvl) : 0;
      ctx.path({
        d: "M 245 " + fy + " Q " + (350 + wave + spasmOffset) + " " + (fy + 14 * env.lvl) + " 470 " + (fy + 10),
        fill: "none",
        stroke: env.lvl > 0.1 ? "#dc2626" : "#64748b",
        "stroke-width": 2 + 1.5 * env.lvl,
        opacity: 0.6 + 0.35 * env.lvl
      });
    }

    const tpCX = 350 + spasmOffset;
    const tpCY = 210;
    if (env.lvl > 0.05) {
      ctx.circle({ cx: tpCX, cy: tpCY, r: 16 + 14 * env.lvl, fill: "#7f1d1d", opacity: env.lvl * 0.85 });
      ctx.circle({ cx: tpCX, cy: tpCY, r: 8 + 6 * env.lvl, fill: "#dc2626", opacity: env.lvl * 0.95 });
      for (let r = 1; r <= 3; r++) {
        ctx.circle({
          cx: tpCX, cy: tpCY, r: 24 + r * 14 * env.lvl,
          fill: "none", stroke: PALETTE.warn, "stroke-width": 1.5,
          "stroke-dasharray": "4 4", opacity: env.lvl * (0.8 - r * 0.2)
        });
      }
    }

    if (env.rep > 0.05) {
      ctx.line({ x1: 420, y1: 135, x2: tpCX, y2: tpCY, stroke: "#facc15", "stroke-width": 2.5, "stroke-linecap": "round", opacity: env.rep });
      ctx.circle({ cx: 422, cy: 133, r: 3.5, fill: "#facc15", opacity: env.rep });
      ctx.circle({ cx: tpCX, cy: tpCY, r: 30, fill: "none", stroke: PALETTE.ok, "stroke-width": 2.5, opacity: env.rep * 0.9 });
      for (let w = 0; w < 3; w++) {
        const wy = 230 + w * 28;
        ctx.line({ x1: 270, y1: wy, x2: 430, y2: wy, stroke: PALETTE.ok, "stroke-width": 2, "stroke-linecap": "round", opacity: env.rep * 0.8 });
      }
    }

    ctx.text({ x: 154, y: 312, "text-anchor": "middle", "font-size": 11, fill: "#94a3b8" }, "頸椎骨骼椎體");
    ctx.text({ x: 235, y: 312, "text-anchor": "middle", "font-size": 11, fill: "#94a3b8" }, "棘突項韌帶");
    ctx.text({ x: 370, y: 325, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: env.lvl > 0.1 ? "#fca5a5" : "#cbd5e1" }, "頸深筋膜攣急點");
  }

  // 牙科齒質剖面解剖：牙冠琺瑯質、象牙質小管射線、牙髓神經血管束、齲洞崩塌與樹脂光固化充填
  function pmDentalCariesSection(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });

    ctx.path({
      d: "M 100 240 C 170 265 240 255 280 260 C 320 255 390 265 460 240 L 460 330 L 100 330 Z",
      fill: PALETTE.skin, opacity: 0.85
    });
    ctx.rect({ x: 130, y: 285, width: 300, height: 45, rx: 8, fill: "#1e293b", stroke: "#334155", "stroke-width": 1 });
    ctx.text({ x: 280, y: 320, "text-anchor": "middle", "font-size": 10, fill: "#64748b" }, "牙槽骨質支撐");

    ctx.path({
      d: "M 190 145 C 200 115 250 112 280 125 C 310 112 360 115 370 145 C 385 180 375 240 355 285 C 345 310 330 315 320 285 C 310 255 300 235 280 235 C 260 235 250 255 240 285 C 230 315 215 310 205 285 C 185 240 175 180 190 145 Z",
      fill: PALETTE.pale, stroke: "#cbd5e1", "stroke-width": 2
    });

    ctx.path({
      d: "M 205 155 C 215 132 250 130 280 140 C 310 130 345 132 355 155 C 368 185 360 235 342 275 C 335 295 325 295 318 275 C 308 245 295 230 280 230 C 265 230 252 245 242 275 C 235 295 225 295 218 275 C 200 235 192 185 205 155 Z",
      fill: "#fef3c7", stroke: "#fde68a", "stroke-width": 1.2
    });

    for (let dt = 0; dt < 8; dt++) {
      const angle = (dt / 7) * Math.PI;
      const dtx1 = 280 + Math.cos(angle) * 35;
      const dty1 = 180 - Math.sin(angle) * 25;
      const dtx2 = 280 + Math.cos(angle) * 65;
      const dty2 = 180 - Math.sin(angle) * 45;
      ctx.line({ x1: dtx1, y1: dty1, x2: dtx2, y2: dty2, stroke: "#fef08a", "stroke-width": 0.8, opacity: 0.6 });
    }

    ctx.path({
      d: "M 255 175 C 265 160 295 160 305 175 C 315 190 310 235 305 270 C 300 250 295 215 280 205 C 265 215 260 250 255 270 C 250 235 245 190 255 175 Z",
      fill: PALETTE.blood, stroke: "#ef4444", "stroke-width": 1.5, opacity: 0.85
    });

    ctx.path({
      d: "M 280 170 L 280 205 M 275 195 L 260 265 M 285 195 L 300 265",
      fill: "none", stroke: "#fca5a5", "stroke-width": 1.5
    });

    if (env.lvl > 0.05) {
      const cariesDepth = 12 + 28 * env.lvl;
      const cariesWidth = 16 + 24 * env.lvl;
      ctx.path({
        d: "M " + (280 - cariesWidth) + " 124 Q 280 " + (124 + cariesDepth) + " " + (280 + cariesWidth) + " 124 Q 280 " + (120 + cariesDepth * 0.4) + " " + (280 - cariesWidth) + " 124 Z",
        fill: "#0f172a", stroke: "#450a0a", "stroke-width": 1.5
      });
      ctx.ellipse({
        cx: 280, cy: 124 + cariesDepth * 0.6, rx: cariesWidth * 0.7, ry: cariesDepth * 0.4,
        fill: "#450a0a", opacity: env.lvl * 0.75
      });
      for (let cb = 0; cb < 4; cb++) {
        ctx.circle({
          cx: 275 + (cb % 2 === 0 ? -7 : 7), cy: 130 + cb * 6 * env.lvl,
          r: 2.5, fill: PALETTE.warn, opacity: env.lvl
        });
      }
    }

    if (env.rep > 0.05) {
      ctx.ellipse({
        cx: 280, cy: 132, rx: 25, ry: 12,
        fill: PALETTE.gel, stroke: PALETTE.ok, "stroke-width": 1.5, opacity: env.rep * 0.95
      });
      ctx.circle({
        cx: 280, cy: 132, r: 35,
        fill: "none", stroke: "#38bdf8", "stroke-width": 2.5, opacity: env.rep * 0.75
      });
      ctx.text({ x: 280, y: 110, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#38bdf8", opacity: env.rep }, "光固化樹脂密合");
    }

    ctx.text({ x: 150, y: 135, "font-size": 11, fill: "#94a3b8" }, "牙釉質琺瑯質");
    ctx.text({ x: 150, y: 175, "font-size": 11, fill: "#fde68a" }, "象牙質小管");
    ctx.text({ x: 410, y: 195, "font-size": 11, fill: "#fca5a5" }, "牙髓腔神經血管");
    ctx.text({ x: 120, y: 270, "font-size": 11, fill: "#cbd5e1" }, "牙齦黏膜");
  }

  // Phase 40：次專科解剖圖元（眼底視網膜、耳鼻喉氣道、泌尿生殖、進階牙周、中醫特種針灸）
  function pmOphthalmicRetina(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    ctx.path({ d: "M 90 140 C 200 120 360 120 470 140 L 470 320 C 360 300 200 300 90 320 Z", fill: "#1e293b", opacity: 0.6 });
    ctx.path({ d: "M 90 280 Q 280 320 470 280", fill: "none", stroke: "#eab308", "stroke-width": 4 });
    if (env.lvl > 0.05) {
      for (let i = 0; i < 5; i++) {
        ctx.circle({ cx: 160 + i * 60, cy: 295 - Math.sin(i) * 15, r: 4 + 3 * env.lvl, fill: "#facc15", stroke: "#713f12", "stroke-width": 1 });
      }
    }
    if (env.rep > 0.05) {
      ctx.circle({ cx: 280, cy: 220, r: 45, fill: "none", stroke: "#38bdf8", "stroke-width": 2, opacity: env.rep });
    }
    ctx.text({ x: 100, y: 135, "font-size": 11, fill: "#94a3b8" }, "玻璃體膠體");
    ctx.text({ x: 100, y: 265, "font-size": 11, fill: "#fde68a" }, "視網膜色素上皮");
  }

  function pmOphthalmicAnterior(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    ctx.ellipse({ cx: 280, cy: 225, rx: 115, ry: 72, fill: "#f8fafc", stroke: "#64748b", "stroke-width": 2 });
    ctx.circle({ cx: 280, cy: 225, r: 46, fill: "#1e3a8a", stroke: "#38bdf8", "stroke-width": 2 });
    ctx.circle({ cx: 280, cy: 225, r: 20, fill: "#020617", opacity: 0.92 });
    if (env.lvl > 0.05) {
      ctx.ellipse({ cx: 280, cy: 225, rx: 52, ry: 34, fill: "#ef4444", opacity: 0.25 * env.lvl });
    }
    if (env.rep > 0.05) {
      ctx.circle({ cx: 280, cy: 225, r: 54, fill: "none", stroke: "#22c55e", "stroke-width": 2.5, opacity: env.rep });
    }
    ctx.text({ x: 96, y: 136, "font-size": 11, fill: "#93c5fd" }, "角膜・結膜・前房水晶體");
  }

  function pmENTAirway(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    const edema = 35 * env.lvl;
    ctx.path({ d: "M 150 140 Q " + (200 + edema) + " 225 150 310", fill: "#ef4444", opacity: 0.75 });
    ctx.path({ d: "M 410 140 Q " + (360 - edema) + " 225 410 310", fill: "#ef4444", opacity: 0.75 });
    ctx.line({ x1: 280, y1: 130, x2: 280, y2: 320, stroke: "#38bdf8", "stroke-width": Math.max(4, 20 - edema) });
    ctx.text({ x: 120, y: 135, "font-size": 11, fill: "#fca5a5" }, "喉頭黏膜聲門");
    ctx.text({ x: 380, y: 135, "font-size": 11, fill: "#38bdf8" }, "氣道截面");
  }

  function pmUroGenital(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    for (let v = 0; v < 4; v++) {
      const vx = 180 + v * 60;
      ctx.path({ d: "M " + vx + " 130 Q " + (vx + 20) + " 220 " + vx + " 310", fill: "none", stroke: "#3b82f6", "stroke-width": 4 + 4 * env.lvl });
    }
    if (env.rep > 0.05) {
      ctx.rect({ x: 150, y: 210, width: 260, height: 20, rx: 4, fill: "#10b981", opacity: env.rep * 0.7 });
    }
    ctx.text({ x: 100, y: 135, "font-size": 11, fill: "#93c5fd" }, "骨盆深部靜脈叢");
  }

  function pmDentalPeriodontal(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    ctx.rect({ x: 250, y: 130, width: 60, height: 180, rx: 6, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
    const defectH = 60 * env.lvl;
    ctx.rect({ x: 190, y: 220, width: 55, height: defectH, fill: "#7f1d1d", opacity: 0.85 });
    ctx.rect({ x: 315, y: 220, width: 55, height: defectH, fill: "#7f1d1d", opacity: 0.85 });
    if (env.rep > 0.05) {
      ctx.line({ x1: 180, y1: 215, x2: 180, y2: 300, stroke: "#38bdf8", "stroke-width": 3, opacity: env.rep });
      ctx.line({ x1: 380, y1: 215, x2: 380, y2: 300, stroke: "#38bdf8", "stroke-width": 3, opacity: env.rep });
    }
    ctx.text({ x: 120, y: 140, "font-size": 11, fill: "#94a3b8" }, "牙周囊袋骨缺損");
  }

  function pmTCMSpecialAcup(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    ctx.line({ x1: 100, y1: 225, x2: 460, y2: 225, stroke: "#475569", "stroke-width": 6 });
    ctx.circle({ cx: 280, cy: 225, r: 18 + 14 * env.lvl, fill: "#78350f", opacity: 0.85 });
    if (env.rep > 0.05) {
      ctx.line({ x1: 280, y1: 130, x2: 280, y2: 225, stroke: "#facc15", "stroke-width": 3, "stroke-linecap": "round", opacity: env.rep });
      ctx.circle({ cx: 280, cy: 225, r: 28, fill: "none", stroke: "#22c55e", "stroke-width": 2, opacity: env.rep });
    }
    ctx.text({ x: 100, y: 140, "font-size": 11, fill: "#fde047" }, "督脈經穴與深筋膜");
  }

  const PATHO_DRAWERS = {
    respiratory_mucosa: pmRespiratory,
    vascular_metabolic: pmVascular,
    gi_tract: pmGI,
    skin_barrier: pmSkin,
    joint_spine: pmJoint,
    uro_pelvic: pmUro,
    dental_oral: pmDental,
    tcm_meridian: pmTCM,
    endocrine_receptor: pmEndocrine,
    ophthalmic_retina: pmOphthalmicRetina,
    ophthalmic_anterior: pmOphthalmicAnterior,
    ent_airway: pmENTAirway,
    uro_genital: pmUroGenital,
    dental_periodontal: pmDentalPeriodontal,
    tcm_special_acup: pmTCMSpecialAcup
  };

  function pmOralMucosaLesion(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    // 上下唇與口腔黏膜基底層
    ctx.path({ d: "M 130 165 Q 280 120 430 165 L 430 295 Q 280 330 130 295 Z", fill: "#450a0a", stroke: "#fb7185", "stroke-width": 2, opacity: 0.9 });
    // 舌背／口腔黏膜表層
    ctx.path({ d: "M 165 215 Q 280 175 395 215 Q 385 280 280 288 Q 175 280 165 215 Z", fill: "#9f1239", stroke: "#fda4af", "stroke-width": 1.8 });
    // 白色偽膜／黏膜囊腫病灶
    if (env.lvl > 0.05) {
      const r = 10 + 18 * env.lvl;
      ctx.ellipse({ cx: 235, cy: 222, rx: r * 1.1, ry: r * 0.65, fill: "#f8fafc", stroke: "#fca5a5", "stroke-width": 1.5, opacity: Math.min(0.95, 0.35 + env.lvl) });
      ctx.ellipse({ cx: 318, cy: 236, rx: r * 0.9, ry: r * 0.55, fill: "#f8fafc", stroke: "#fca5a5", "stroke-width": 1.5, opacity: Math.min(0.95, 0.35 + env.lvl) });
    }
    if (env.rep > 0.05) {
      ctx.path({ d: "M 180 220 Q 280 190 380 220", fill: "none", stroke: "#22c55e", "stroke-width": 3, opacity: env.rep });
    }
    ctx.text({ x: 96, y: 136, "font-size": 11, fill: "#fda4af" }, "口腔黏膜・舌背・唾液腺");
  }

  function pmTMJJoint(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    // 顳骨關節窩 (Glenoid Fossa)
    ctx.path({ d: "M 170 155 Q 260 120 350 165 Q 380 180 410 165 L 410 135 L 170 135 Z", fill: "#cbd5e1", stroke: "#94a3b8", "stroke-width": 2 });
    // 下顎髁突 (Mandibular Condyle)
    ctx.path({ d: "M 225 315 L 245 235 Q 275 195 305 235 L 325 315 Z", fill: "#e2e8f0", stroke: "#94a3b8", "stroke-width": 2 });
    // 關節盤 (Articular Disc)：受壓時向前移位
    const shiftX = -38 * env.lvl + 28 * env.rep;
    const shiftY = 14 * env.lvl - 10 * env.rep;
    ctx.ellipse({ cx: 275 + shiftX, cy: 192 + shiftY, rx: 34, ry: 9, fill: env.lvl > 0.2 ? "#f97316" : "#38bdf8", stroke: "#f8fafc", "stroke-width": 1.5 });
    ctx.text({ x: 96, y: 136, "font-size": 11, fill: "#bae6fd" }, "顳顎關節窩・關節盤・髁突");
  }

  function pmMesiodensArch(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    // 上顎牙齦弓
    ctx.path({ d: "M 120 155 Q 280 125 440 155 L 440 215 Q 280 195 120 215 Z", fill: "#9f1239", opacity: 0.85 });
    // 兩顆正中門齒
    ctx.rect({ x: 185, y: 190, width: 58, height: 85, rx: 8, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
    ctx.rect({ x: 317, y: 190, width: 58, height: 85, rx: 8, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
    // 正中多生小錐齒 (Mesiodens)
    const drop = 18 * env.lvl * (1 - env.rep);
    ctx.path({ d: `M 262 ${175 + drop} L 298 ${175 + drop} L 280 ${252 + drop} Z`, fill: "#fde047", stroke: "#f97316", "stroke-width": 2, opacity: 1 - 0.75 * env.rep });
    ctx.text({ x: 96, y: 136, "font-size": 11, fill: "#fde68a" }, "上顎正中門齒與多生錐齒");
  }

  function pmDentalImplantPeri(ctx, env) {
    ctx.rect({ x: 70, y: 110, width: 420, height: 230, rx: 16, fill: "#080e1a", stroke: "#1e293b", "stroke-width": 1.5 });
    // 齒槽骨與牙齦
    ctx.rect({ x: 140, y: 210, width: 280, height: 105, rx: 8, fill: "#7f1d1d", opacity: 0.55 });
    // 植體周圍盤狀骨缺損
    const loss = 26 * env.lvl;
    ctx.path({ d: `M 245 210 L 215 210 L 235 ${215 + loss} L 325 ${215 + loss} L 345 210 L 315 210 Z`, fill: "#ef4444", opacity: 0.7 * env.lvl });
    // 鈦金屬螺紋植體與牙冠
    ctx.rect({ x: 256, y: 135, width: 48, height: 55, rx: 8, fill: "#f8fafc", stroke: "#94a3b8", "stroke-width": 2 });
    ctx.rect({ x: 266, y: 190, width: 28, height: 110, rx: 4, fill: "#64748b", stroke: "#cbd5e1", "stroke-width": 1.8 });
    for (let y = 205; y <= 285; y += 16) {
      ctx.line({ x1: 264, y1: y, x2: 296, y2: y + 4, stroke: "#e2e8f0", "stroke-width": 2 });
    }
    if (env.rep > 0.05) {
      ctx.rect({ x: 222, y: 212, width: 38, height: 24, rx: 4, fill: "#22c55e", opacity: env.rep * 0.7 });
      ctx.rect({ x: 300, y: 212, width: 38, height: 24, rx: 4, fill: "#22c55e", opacity: env.rep * 0.7 });
    }
    ctx.text({ x: 96, y: 136, "font-size": 11, fill: "#cbd5e1" }, "人工植體螺紋與周圍骨");
  }

  // 依據解剖標記與器官系統派發專業解剖繪圖函式
  function pmPickAnatomyDrawer(p) {
    const osys = (p.organ_system || "");
    const oLabel = (p.organ_label || "");
    const aTarget = (p.anatomy_target || "");
    const lLabel = (p.lesion_label || "");
    const combined = oLabel + " " + aTarget + " " + lLabel;

    // 1. 明確的特定解剖部位（不受一般器官字眼誤搶）
    if (combined.indexOf("扁桃") >= 0 || combined.indexOf("懸雍垂") >= 0) {
      return pmPharynxTonsil;
    }
    if (combined.indexOf("落枕") >= 0 || combined.indexOf("頸深筋膜") >= 0 || combined.indexOf("項韌帶") >= 0 || combined.indexOf("頸椎") >= 0) {
      return pmCervicalSpineFascia;
    }

    // 2. 若已明確指定非牙科/非通用之器官系統，優先尊重 organ_system（避免「雞眼」命中「眼」、「肛裂齒狀線」命中「齒」、「中耳黏膜」命中「口腔黏膜」）
    if (osys && osys !== "dental_oral" && osys !== "dental_periodontal" && osys !== "respiratory_mucosa") {
      if (osys === "ophthalmic_anterior") return pmOphthalmicAnterior;
      if (osys === "ophthalmic_retina") return pmOphthalmicRetina;
      if (osys === "ent_airway") return pmENTAirway;
      if (osys === "uro_genital") return pmUroGenital;
      if (osys === "tcm_special_acup") return pmTCMSpecialAcup;
      if (PATHO_DRAWERS[osys]) return PATHO_DRAWERS[osys];
    }

    // 3. 牙科／口腔細分部位：三叉神經 / 顳顎關節 / 正中多生牙 / 齒列阻生 / 人工植體 / 乾槽症 / 口腔黏膜與唾液腺
    if (combined.indexOf("三叉神經") >= 0) {
      return pmVascular;
    }
    if (combined.indexOf("顳顎") >= 0 || combined.indexOf("關節盤") >= 0) {
      return pmTMJJoint;
    }
    if (combined.indexOf("多生牙") >= 0 || combined.indexOf("正中多生") >= 0 || combined.indexOf("恆牙") >= 0 || combined.indexOf("乳牙") >= 0 || combined.indexOf("齒列") >= 0 || combined.indexOf("阻生") >= 0) {
      return pmMesiodensArch;
    }
    if (combined.indexOf("植體") >= 0 || combined.indexOf("植牙") >= 0) {
      return pmDentalImplantPeri;
    }
    if (combined.indexOf("乾槽") >= 0) {
      return pmDentalPeriodontal;
    }
    if (osys === "dental_oral" && (combined.indexOf("念珠菌") >= 0 || combined.indexOf("鵝口瘡") >= 0 || combined.indexOf("扁平苔") >= 0 || combined.indexOf("白斑") >= 0 || combined.indexOf("黏膜") >= 0 || combined.indexOf("唾液腺") >= 0 || combined.indexOf("舌下腺") >= 0 || combined.indexOf("口底") >= 0 || combined.indexOf("黏液囊") >= 0 || combined.indexOf("唇") >= 0 || combined.indexOf("口瘡") >= 0 || combined.indexOf("口炎") >= 0 || combined.indexOf("牙齦纖") >= 0 || combined.indexOf("牙齦瘤") >= 0)) {
      return pmOralMucosaLesion;
    }
    if (osys === "dental_oral") {
      return pmDentalCariesSection;
    }
    if (osys === "dental_periodontal") {
      return pmDentalPeriodontal;
    }

    return PATHO_DRAWERS[osys] || pmRespiratory;
  }

  // Blueprint 14：器官病理機轉（Phase 35-02）
  function drawPathologyMechanism(ctx, params, u) {
    const p = params || {};
    const sev = clampNumber(p.severity_level, 1, 5);
    const amp = 0.5 + 0.1 * sev;
    const env = {
      u: u,
      inv: pmRange(u, 0, 0.35),
      lvl: amp * pmRange(u, 0.2, 0.55) * (1 - 0.7 * pmRange(u, 0.6, 1.0)),
      rep: pmRange(u, 0.6, 1.0),
      amp: amp
    };
    pmDrawFrame(ctx, p);
    const drawer = pmPickAnatomyDrawer(p);
    drawer(ctx, env);
    pmDrawMicro(ctx, env, p);
    drawStepPills(ctx, p.step_labels, u);
  }

  // Blueprint 15：衛教行動與急診紅旗警訊（Phase 53-01）
  function drawCareRedflag(ctx, params, u) {
    const p = params || {};
    const careItems = Array.isArray(p.care_items) ? p.care_items : [];
    const redFlags = Array.isArray(p.red_flags) ? p.red_flags : [];
    const urg = clampNumber(p.urgency_level, 1, 5);

    // 外框底板（維持 y <= 398，避免與 y=414..500 字幕區重疊）
    ctx.rect({ x: 24, y: 24, width: 752, height: 376, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });
    ctx.text({ x: 46, y: 54, "font-size": 14, "font-weight": "bold", fill: "#93c5fd" }, "【日常衛教重點與急診紅旗警訊】");
    if (p.myth_note) {
      ctx.rect({ x: 350, y: 36, width: 406, height: 26, rx: 13, fill: "#0f172a", stroke: "#38bdf8", "stroke-width": 1.2 });
      ctx.text({ x: 553, y: 53, "text-anchor": "middle", "font-size": 11, fill: "#bae6fd" }, "💡 " + String(p.myth_note).slice(0, 24));
    }

    // 左側：日常預防行動（x: 42..386, y: 76..334）
    ctx.rect({ x: 42, y: 76, width: 344, height: 258, rx: 12, fill: "#0f172a", stroke: "#1e3a2f", "stroke-width": 1.5 });
    ctx.text({ x: 60, y: 102, "font-size": 13, "font-weight": "bold", fill: "#4ade80" }, "✅ 日常照護與預防行動");
    const careCount = Math.min(careItems.length, 4);
    for (let i = 0; i < careCount; i++) {
      const reveal = pmRange(u, i * 0.14, i * 0.14 + 0.24);
      const cy = 118 + i * 52;
      const op = 0.25 + 0.75 * reveal;
      ctx.rect({ x: 58, y: cy, width: 312, height: 42, rx: 10, fill: reveal > 0.5 ? "#14332a" : "#111827", stroke: reveal > 0.5 ? "#22c55e" : "#334155", "stroke-width": reveal > 0.5 ? 1.8 : 1.2, opacity: op });
      ctx.circle({ cx: 80, cy: cy + 21, r: 10, fill: reveal > 0.5 ? "#22c55e" : "#334155", opacity: op });
      ctx.text({ x: 80, y: cy + 25, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#052e16", opacity: op }, "✓");
      ctx.text({ x: 100, y: cy + 26, "font-size": 13, "font-weight": "bold", fill: "#ecfdf5", opacity: op }, String(careItems[i] || "").slice(0, 12));
    }

    // 右側：急診紅旗警訊（x: 414..758, y: 76..334）
    const pulse = 0.5 + 0.5 * Math.sin(u * Math.PI * (2 + urg * 0.5));
    ctx.rect({ x: 414, y: 76, width: 344, height: 258, rx: 12, fill: "#1f1215", stroke: "#ef4444", "stroke-width": 1.5 + 1.2 * pulse });
    ctx.circle({ cx: 436, cy: 97, r: 6, fill: "#ef4444", opacity: 0.45 + 0.55 * pulse });
    ctx.text({ x: 450, y: 102, "font-size": 13, "font-weight": "bold", fill: "#fca5a5" }, "🚨 何時必須立即就醫（紅旗警訊）");
    const rfCount = Math.min(redFlags.length, 4);
    for (let j = 0; j < rfCount; j++) {
      const rfReveal = pmRange(u, 0.25 + j * 0.14, 0.45 + j * 0.14);
      const ry = 118 + j * 52;
      const op = 0.3 + 0.7 * rfReveal;
      ctx.rect({ x: 430, y: ry, width: 312, height: 42, rx: 10, fill: "#3b1219", stroke: rfReveal > 0.5 ? "#f87171" : "#7f1d1d", "stroke-width": 1.6, opacity: op });
      ctx.circle({ cx: 452, cy: ry + 21, r: 9, fill: "#ef4444", opacity: op });
      ctx.text({ x: 452, y: ry + 25, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#ffffff", opacity: op }, "!");
      ctx.text({ x: 470, y: ry + 26, "font-size": 13, "font-weight": "bold", fill: "#fee2e2", opacity: op }, String(redFlags[j] || "").slice(0, 12));
    }

    // 底部：一句話記牢（y: 346..392，與 y:414 字幕保持 22px 安全距離）
    const twReveal = pmRange(u, 0.55, 0.85);
    ctx.rect({ x: 42, y: 346, width: 716, height: 44, rx: 10, fill: "#0b1324", stroke: "#f59e0b", "stroke-width": 1.6, opacity: 0.4 + 0.6 * twReveal });
    ctx.text({ x: 60, y: 373, "font-size": 12, "font-weight": "bold", fill: "#fbbf24", opacity: 0.5 + 0.5 * twReveal }, "一句話記牢：");
    ctx.text({ x: 152, y: 373, "font-size": 13, "font-weight": "bold", fill: "#fef3c7", opacity: 0.5 + 0.5 * twReveal }, String(p.takeaway || "").slice(0, 36));
  }

  const blueprints = {
    process_diagram: {
      params: ["source", "particles", "container_layers", "step_labels"],
      defaults: {
        "source": {
                "label": "皮下脂肪",
                "fill": "skin"
        },
        "particles": 5,
        "container_layers": [
                {
                        "label": "油滴",
                        "fill": "oil",
                        "weight": 2,
                        "keep": false
                },
                {
                        "label": "純化脂肪",
                        "fill": "fat",
                        "weight": 3,
                        "keep": true
                },
                {
                        "label": "血水",
                        "fill": "blood",
                        "weight": 2,
                        "keep": false
                }
        ],
        "step_labels": [
                "微創抽取",
                "離心分層",
                "保留純化脂肪"
        ]
},
      draw: drawProcessDiagram
    },
    contrast: {
      params: ["left", "right"],
      defaults: {
        "left": {
                "title": "單處過量",
                "note": "較易出現硬塊",
                "mode": "mass",
                "core_effect": "dim",
                "core_label": "中心缺血",
                "footnote": "單處集中：不易獲取充足養分",
                "unit_fill": "fat"
        },
        "right": {
                "title": "分層少量",
                "note": "接觸周圍組織",
                "mode": "layered",
                "rows": 3,
                "per_row": 5,
                "footnote": "多層分散：接觸周圍健康組織",
                "unit_fill": "fat"
        }
},
      draw: drawContrast
    },
    timeline: {
      params: ["milestones", "unit_effect", "connectors", "units", "unit_fill"],
      defaults: {
        "milestones": [
                "術後初期",
                "微血管長入",
                "狀態穩定"
        ],
        "unit_effect": "mature",
        "connectors": "vessels",
        "units": 3,
        "unit_fill": "fat"
},
      draw: drawTimeline
    },
    skin_energy: {
      params: ["mode", "probe_label", "layer_labels", "focal_points", "energy_fill", "step_labels"],
      defaults: {
        "mode": "focused",
        "probe_label": "聚焦探頭",
        "layer_labels": [
                "表皮層",
                "真皮膠原層",
                "筋膜層"
        ],
        "focal_points": 5,
        "energy_fill": "accent",
        "step_labels": [
                "能量精準傳遞",
                "深層熱凝結點",
                "膠原緊縮拉提"
        ]
},
      draw: drawSkinEnergy
    },
    laser_action: {
      params: ["mode", "beam_label", "target_label", "layer_labels", "beam_fill", "step_labels"],
      defaults: {
        "mode": "shatter",
        "beam_label": "皮秒光束",
        "target_label": "色素團塊",
        "layer_labels": [
                "表皮角質層",
                "真皮基底層"
        ],
        "beam_fill": "accent",
        "step_labels": [
                "短脈衝光束照射",
                "光震波擊碎色素",
                "微細粉塵代謝"
        ]
},
      draw: drawLaserAction
    },
    neuromuscular: {
      params: ["nerve_label", "muscle_label", "surface_label", "blocker_fill", "step_labels"],
      defaults: {
        "nerve_label": "運動神經末梢",
        "muscle_label": "過度收縮肌肉",
        "surface_label": "動態表情皺紋",
        "blocker_fill": "ok",
        "step_labels": [
                "精準微量注射",
                "調節神經訊號",
                "肌肉放鬆撫平"
        ]
},
      draw: drawNeuromuscular
    },
    dermal_support: {
      params: ["filler_label", "layer_labels", "droplets", "filler_fill", "step_labels"],
      defaults: {
        "filler_label": "親水凝膠",
        "layer_labels": [
                "表皮輪廓層",
                "真皮皮下層"
        ],
        "droplets": 6,
        "filler_fill": "gel",
        "step_labels": [
                "評估凹陷部位",
                "深淺分層注入",
                "立體支撐平順"
        ]
},
      draw: drawDermalSupport
    },
    cyst_excision: {
      params: ["cyst_label", "sac_label", "core_label", "layer_labels", "sac_fill", "step_labels"],
      defaults: {
        "cyst_label": "粉瘤囊腫",
        "sac_label": "完整包膜",
        "core_label": "角質分泌物",
        "layer_labels": [
                "表皮層",
                "皮下真皮層"
        ],
        "sac_fill": "accent",
        "step_labels": [
                "微創切口定位",
                "減壓排空引流",
                "完整囊袋剝離"
        ]
},
      draw: drawCystExcision
    },
    nail_matrix: {
      params: ["nail_label", "fold_label", "spicule_label", "matrix_label", "matrix_fill", "step_labels"],
      defaults: {
        "nail_label": "趾甲板",
        "fold_label": "側甲襞",
        "spicule_label": "嵌甲尖刺",
        "matrix_label": "甲基質生長板",
        "matrix_fill": "warn",
        "step_labels": [
                "嵌甲邊緣游離",
                "縱向側切移除",
                "甲床基質重整"
        ]
},
      draw: drawNailMatrix
    },
    subdermal_curettage: {
      params: ["target_label", "shaver_label", "layer_labels", "tool_fill", "step_labels"],
      defaults: {
        "target_label": "頂漿腺組織",
        "shaver_label": "微創旋轉刀",
        "layer_labels": [
                "真皮深層",
                "皮下脂肪層"
        ],
        "tool_fill": "accent",
        "step_labels": [
                "微創切口入路",
                "旋轉刮除分離",
                "負壓即時抽吸"
        ]
},
      draw: drawSubdermalCurettage
    },
    deep_plane_facelift: {
      params: ["layer_labels", "smas_label", "anchor_label", "ligament_label", "suture_fill", "step_labels"],
      defaults: {
        "layer_labels": [
                "表皮輪廓層",
                "SMAS筋膜層",
                "堅韌骨膜基底"
        ],
        "smas_label": "SMAS筋膜瓣",
        "anchor_label": "骨膜錨定點",
        "ligament_label": "維持韌帶",
        "suture_fill": "accent",
        "step_labels": [
                "微創切口解離韌帶",
                "45度提拉骨膜錨定",
                "表皮零張力無壓縫合"
        ]
},
      draw: drawDeepPlaneFacelift
    },
    corset_platysmaplasty: {
      params: ["layer_labels", "muscle_label", "fat_label", "suture_label", "suture_fill", "step_labels"],
      defaults: {
        "layer_labels": [
                "表皮與皮下層",
                "闊頸肌與深層墊",
                "頸前筋膜深層"
        ],
        "muscle_label": "兩側闊頸肌",
        "fat_label": "深層脂肪墊",
        "suture_label": "馬甲式對縫",
        "suture_fill": "accent",
        "step_labels": [
                "微創入路修整脂肪",
                "闊頸肌馬甲式對縫",
                "緊緻吊帶俐落頸角"
        ]
},
      draw: drawCorsetPlatysmaplasty
    },
    nerve_pathway: {
      params: ["nerve", "origin_label", "region_label", "lesion_label", "step_labels"],
      defaults: {
        "nerve": "dermatome_thoracic",
        "origin_label": "脊髓神經節",
        "region_label": "單側胸腹皮節",
        "lesion_label": "帶狀群聚水泡",
        "step_labels": ["病毒潛伏神經節", "沿感覺神經擴散", "單側帶狀水泡"]
      },
      draw: function drawNervePathway(ctx, params, u) {
        ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
        ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 });
        const nerve = (params && params.nerve) || "dermatome_thoracic";
        const originLabel = (params && params.origin_label) || "脊髓神經節";
        const regionLabel = (params && params.region_label) || "單側胸腹皮節";
        const lesionLabel = (params && params.lesion_label) || "帶狀群聚水泡";
        const steps = (params && Array.isArray(params.step_labels) && params.step_labels.length === 3)
          ? params.step_labels
          : ["病毒潛伏神經節", "沿感覺神經擴散", "單側帶狀水泡"];

        // 左側解剖輪廓區
        ctx.rect({ x: 48, y: 48, width: 340, height: 340, rx: 14, fill: "#0f172a", stroke: "#334155", "stroke-width": 1.5 });
        if (nerve === "sciatic") {
          // 腰臀到大腿後側、小腿外側
          ctx.path({ d: "M 160 110 L 240 110 L 255 210 L 240 380 L 205 380 L 200 240 L 185 380 L 150 380 L 145 210 Z", fill: "#1e293b", stroke: "#64748b", "stroke-width": 2 });
          ctx.circle({ cx: 200, cy: 155, r: 8, fill: "#f59e0b" });
          ctx.path({ d: "M 200 155 Q 230 190 232 260 T 234 365", fill: "none", stroke: "#ef4444", "stroke-width": 4.5, "stroke-linecap": "round" });
          ctx.text({ x: 200, y: 140, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fde047" }, originLabel);
        } else if (nerve === "trigeminal") {
          // 臉部側面與 V1/V2/V3 三支分布
          ctx.path({ d: "M 150 120 C 210 100 270 135 265 205 C 262 245 245 280 215 305 L 155 305 Z", fill: "#1e293b", stroke: "#64748b", "stroke-width": 2 });
          ctx.circle({ cx: 175, cy: 205, r: 8, fill: "#f59e0b" });
          ctx.path({ d: "M 175 205 Q 210 150 248 145", fill: "none", stroke: "#38bdf8", "stroke-width": 3 });
          ctx.path({ d: "M 175 205 Q 215 195 255 200", fill: "none", stroke: "#f59e0b", "stroke-width": 3 });
          ctx.path({ d: "M 175 205 Q 215 245 242 268", fill: "none", stroke: "#ef4444", "stroke-width": 3 });
          ctx.text({ x: 256, y: 145, "font-size": 11, "font-weight": "bold", fill: "#38bdf8" }, "V1");
          ctx.text({ x: 262, y: 204, "font-size": 11, "font-weight": "bold", fill: "#f59e0b" }, "V2");
          ctx.text({ x: 250, y: 272, "font-size": 11, "font-weight": "bold", fill: "#ef4444" }, "V3");
        } else if (nerve === "median_carpal") {
          // 前臂到掌側拇指、食指、中指與腕隧道壓迫點
          ctx.path({ d: "M 145 360 L 165 240 L 150 175 L 165 130 L 185 135 L 195 170 L 205 120 L 222 125 L 222 170 L 235 125 L 250 132 L 245 185 L 255 155 L 268 165 L 245 245 L 230 360 Z", fill: "#1e293b", stroke: "#64748b", "stroke-width": 2 });
          ctx.path({ d: "M 195 340 L 200 245 L 175 155 M 200 245 L 212 145 M 200 245 L 238 150", fill: "none", stroke: "#ef4444", "stroke-width": 3.5, "stroke-linecap": "round" });
          ctx.circle({ cx: 200, cy: 245, r: 9, fill: "#f59e0b", stroke: "#fef08a", "stroke-width": 2 });
          ctx.text({ x: 200, y: 270, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fde047" }, "腕隧道壓迫點");
        } else {
          // dermatome_thoracic：正面軀幹、脊椎旁神經節、單側肋間水平帶狀皮節 + 群聚水泡
          ctx.circle({ cx: 210, cy: 92, r: 24, fill: "#1e293b", stroke: "#64748b", "stroke-width": 2 });
          ctx.path({ d: "M 145 135 Q 210 122 275 135 L 285 315 L 135 315 Z", fill: "#1e293b", stroke: "#64748b", "stroke-width": 2 });
          ctx.line({ x1: 210, y1: 130, x2: 210, y2: 305, stroke: "#475569", "stroke-width": 3, "stroke-dasharray": "4 4" });
          ctx.circle({ cx: 210, cy: 200, r: 9, fill: "#f59e0b" });
          ctx.text({ x: 162, y: 187, "text-anchor": "middle", "font-size": 11, "font-weight": "bold", fill: "#fde047" }, originLabel);
          // 單側水平帶狀高亮皮節
          ctx.path({ d: "M 210 200 Q 248 203 282 213 L 282 235 Q 248 225 210 220 Z", fill: "rgba(239, 68, 68, 0.35)", stroke: "#ef4444", "stroke-width": 2 });
          // 群聚水泡
          const blisters = [[235, 211], [248, 215], [258, 221], [268, 217], [274, 225]];
          for (let b = 0; b < blisters.length; b++) {
            ctx.circle({ cx: blisters[b][0], cy: blisters[b][1], r: 3.5, fill: "#fecaca", stroke: "#dc2626", "stroke-width": 1.2 });
          }
        }
        ctx.rect({ x: 78, y: 334, width: 280, height: 44, rx: 8, fill: "#450a0a", stroke: "#ef4444", "stroke-width": 1.5 });
        ctx.text({ x: 218, y: 353, "text-anchor": "middle", "font-size": 12, "font-weight": "bold", fill: "#fecaca" }, regionLabel);
        ctx.text({ x: 218, y: 370, "text-anchor": "middle", "font-size": 11, fill: "#fca5a5" }, lesionLabel);

        // 右側三步驟（依 u 分三段逐步出現）
        for (let i = 0; i < 3; i++) {
          const sy = 76 + i * 94;
          const active = u >= i * 0.32;
          ctx.rect({ x: 420, y: sy, width: 324, height: 72, rx: 10, fill: active ? "#1e293b" : "#0f172a", stroke: active ? "#38bdf8" : "#334155", "stroke-width": 1.5, opacity: active ? 1 : 0.4 });
          ctx.text({ x: 444, y: sy + 42, "font-size": 15, "font-weight": "bold", fill: active ? "#f8fafc" : "#64748b" }, `${i + 1}. ${steps[i]}`);
        }
      }
    },
    surgical_action: {
      params: ["anatomy_target", "bone_label", "nerve_label", "nerve_status", "incision_label", "fixation_label", "bone_shift_mm", "protect_nerve", "step_labels"],
      defaults: {
        "anatomy_target": "mandible",
        "bone_label": "下顎骨端",
        "nerve_label": "頦神經",
        "nerve_status": "protected",
        "incision_label": "口內隱痕",
        "fixation_label": "純鈦板釘",
        "bone_shift_mm": 6,
        "protect_nerve": true,
        "step_labels": [
                "口內隱痕切開",
                "保護神經截骨",
                "純鈦板釘固定"
        ]
},
      draw: drawSurgicalAction
    },
    pathology_mechanism: {
      params: ["organ_system", "organ_label", "lesion_label", "trigger_label", "defense_label", "severity_level", "accent_fill", "step_labels"],
      defaults: {
        "organ_system": "respiratory_mucosa",
        "organ_label": "呼吸道黏膜",
        "lesion_label": "充血發炎區",
        "trigger_label": "外來致病源",
        "defense_label": "黏膜屏障修復",
        "severity_level": 3,
        "accent_fill": "warn",
        "step_labels": [
          "致病因子刺激",
          "局部組織發炎",
          "屏障逐步修復"
        ]
      },
      draw: drawPathologyMechanism
    },
    care_redflag: {
      params: ["care_items", "red_flags", "myth_note", "takeaway", "urgency_level"],
      defaults: {
        "care_items": ["均衡高纖飲食", "足量補充水分", "規律適度運動", "遵循醫囑追蹤"],
        "red_flags": ["劇烈持續疼痛", "高燒或畏寒發抖", "異常出血不止"],
        "myth_note": "症狀緩解仍應依醫囑完成追蹤",
        "takeaway": "日常保養不可少，出現紅旗警訊立即就醫。",
        "urgency_level": 4
      },
      draw: drawCareRedflag
    }
  };

  function sceneDuration(scene) {
    if (scene && typeof scene.duration_sec === "number" && Number.isFinite(scene.duration_sec)) {
      if (scene.duration_sec >= 4 && scene.duration_sec <= 12) {
        return Math.round(scene.duration_sec);
      }
    }
    return 8;
  }

  function resolveParams(blueprint, params) {
    if (!blueprints[blueprint]) return {};
    const def = blueprints[blueprint].defaults;
    const out = cloneObject(def);
    if (params && typeof params === "object" && !Array.isArray(params)) {
      mergeDeep(out, params);
    }

    if (blueprint === "surgical_action") {
      out.anatomy_target = String(out.anatomy_target || "mandible");
      out.bone_label = String(out.bone_label || "").slice(0, 8);
      out.nerve_label = String(out.nerve_label || "").slice(0, 8);
      out.nerve_status = String(out.nerve_status || "protected");
      out.incision_label = String(out.incision_label || "").slice(0, 8);
      out.fixation_label = String(out.fixation_label || "").slice(0, 8);
      out.bone_shift_mm = clampNumber(Math.round(out.bone_shift_mm), 0, 15);
      out.protect_nerve = Boolean(out.protect_nerve);
      if (!Array.isArray(out.step_labels) || out.step_labels.length !== 3) {
        out.step_labels = cloneObject(def.step_labels);
      } else {
        out.step_labels = out.step_labels.map(function (s) { return String(s || "").slice(0, 10); });
      }
    } else if (blueprint === "deep_plane_facelift") {
      out.smas_label = String(out.smas_label || "").slice(0, 8);
      out.anchor_label = String(out.anchor_label || "").slice(0, 8);
      out.ligament_label = String(out.ligament_label || "").slice(0, 8);
      if (!PALETTE[out.suture_fill]) out.suture_fill = "accent";
      if (!Array.isArray(out.layer_labels) || out.layer_labels.length !== 3) {
        out.layer_labels = cloneObject(def.layer_labels);
      } else {
        out.layer_labels = out.layer_labels.map(function (s) { return String(s || "").slice(0, 8); });
      }
      if (!Array.isArray(out.step_labels) || out.step_labels.length !== 3) {
        out.step_labels = cloneObject(def.step_labels);
      } else {
        out.step_labels = out.step_labels.map(function (s) { return String(s || "").slice(0, 10); });
      }
    } else if (blueprint === "corset_platysmaplasty") {
      out.muscle_label = String(out.muscle_label || "").slice(0, 8);
      out.fat_label = String(out.fat_label || "").slice(0, 8);
      out.suture_label = String(out.suture_label || "").slice(0, 8);
      if (!PALETTE[out.suture_fill]) out.suture_fill = "accent";
      if (!Array.isArray(out.layer_labels) || out.layer_labels.length !== 3) {
        out.layer_labels = cloneObject(def.layer_labels);
      } else {
        out.layer_labels = out.layer_labels.map(function (s) { return String(s || "").slice(0, 8); });
      }
      if (!Array.isArray(out.step_labels) || out.step_labels.length !== 3) {
        out.step_labels = cloneObject(def.step_labels);
      } else {
        out.step_labels = out.step_labels.map(function (s) { return String(s || "").slice(0, 10); });
      }
    }

    function mergeDeep(target, source) {
      for (const k of Object.keys(source)) {
        const val = source[k];
        if (val === undefined || val === null) continue;
        if (Array.isArray(val)) {
          target[k] = cloneObject(val);
        } else if (typeof val === "object" && typeof target[k] === "object" && !Array.isArray(target[k])) {
          mergeDeep(target[k], val);
        } else {
          target[k] = val;
        }
      }
    }

    if (blueprint === "process_diagram") {
      out.particles = clampNumber(Math.round(out.particles), 4, 12);
      if (!out.source || typeof out.source !== "object") out.source = cloneObject(def.source);
      out.source.label = String(out.source.label || "").slice(0, 8);
      if (!PALETTE[out.source.fill]) out.source.fill = "skin";

      if (!Array.isArray(out.container_layers) || out.container_layers.length < 2) {
        out.container_layers = cloneObject(def.container_layers);
      } else {
        out.container_layers = out.container_layers.slice(0, 4).map(function (layer) {
          return {
            label: String(layer.label || "").slice(0, 6),
            fill: PALETTE[layer.fill] ? layer.fill : "fat",
            weight: clampNumber(Math.round(layer.weight), 1, 5),
            keep: Boolean(layer.keep)
          };
        });
      }

      if (!Array.isArray(out.step_labels) || out.step_labels.length !== 3) {
        out.step_labels = cloneObject(def.step_labels);
      } else {
        out.step_labels = out.step_labels.map(function (s) {
          return String(s || "").slice(0, 10);
        });
      }
    } else if (blueprint === "contrast") {
      if (!out.left || typeof out.left !== "object") out.left = cloneObject(def.left);
      out.left.title = String(out.left.title || "").slice(0, 8);
      out.left.note = String(out.left.note || "").slice(0, 14);
      // 白名單與 src/visual/blueprints.py 的列舉完全一致（不一致會靜默退回預設）
      if (CONTRAST_LEFT_MODES.indexOf(out.left.mode) < 0) out.left.mode = "mass";
      if (out.left.core_effect !== "dim" && out.left.core_effect !== "none") out.left.core_effect = "dim";
      out.left.core_label = String(out.left.core_label || "").slice(0, 8);
      out.left.footnote = String(out.left.footnote || "").slice(0, 16);
      if (!PALETTE[out.left.unit_fill]) out.left.unit_fill = "fat";

      if (!out.right || typeof out.right !== "object") out.right = cloneObject(def.right);
      out.right.title = String(out.right.title || "").slice(0, 8);
      out.right.note = String(out.right.note || "").slice(0, 14);
      if (CONTRAST_RIGHT_MODES.indexOf(out.right.mode) < 0) out.right.mode = "layered";
      out.right.rows = clampNumber(Math.round(out.right.rows), 1, 4);
      out.right.per_row = clampNumber(Math.round(out.right.per_row), 3, 8);
      out.right.footnote = String(out.right.footnote || "").slice(0, 16);
      if (!PALETTE[out.right.unit_fill]) out.right.unit_fill = "fat";
    } else if (blueprint === "timeline") {
      if (!Array.isArray(out.milestones) || out.milestones.length !== 3) {
        out.milestones = cloneObject(def.milestones);
      } else {
        out.milestones = out.milestones.map(function (m) {
          return String(m || "").slice(0, 8);
        });
      }
      if (TIMELINE_UNIT_EFFECTS.indexOf(out.unit_effect) < 0) {
        out.unit_effect = "mature";
      }
      if (TIMELINE_CONNECTORS.indexOf(out.connectors) < 0) {
        out.connectors = "vessels";
      }
      out.units = clampNumber(Math.round(out.units), 2, 5);
      if (!PALETTE[out.unit_fill]) out.unit_fill = "fat";
    } else if (blueprint === "pathology_mechanism") {
      if (PATHO_ORGAN_SYSTEMS.indexOf(out.organ_system) < 0) out.organ_system = "respiratory_mucosa";
      out.organ_label = String(out.organ_label || "").slice(0, 8);
      out.lesion_label = String(out.lesion_label || "").slice(0, 8);
      out.trigger_label = String(out.trigger_label || "").slice(0, 8);
      out.defense_label = String(out.defense_label || "").slice(0, 8);
      out.severity_level = clampNumber(Math.round(out.severity_level), 1, 5);
      if (!PALETTE[out.accent_fill]) out.accent_fill = "warn";
      if (!Array.isArray(out.step_labels) || out.step_labels.length !== 3) {
        out.step_labels = cloneObject(def.step_labels);
      } else {
        out.step_labels = out.step_labels.map(function (s) { return String(s || "").slice(0, 10); });
      }
    } else if (blueprint === "care_redflag") {
      if (!Array.isArray(out.care_items) || out.care_items.length < 3) {
        out.care_items = cloneObject(def.care_items);
      } else {
        out.care_items = out.care_items.slice(0, 4).map(function (s) { return String(s || "").slice(0, 12); });
      }
      if (!Array.isArray(out.red_flags) || out.red_flags.length < 2) {
        out.red_flags = cloneObject(def.red_flags);
      } else {
        out.red_flags = out.red_flags.slice(0, 4).map(function (s) { return String(s || "").slice(0, 12); });
      }
      out.myth_note = String(out.myth_note || "").slice(0, 24);
      out.takeaway = String(out.takeaway || def.takeaway).slice(0, 36);
      out.urgency_level = clampNumber(Math.round(out.urgency_level), 1, 5);
    }

    return out;
  }

  // Phase 49-01：解剖位置相對性（Scene 1 開頭 Macro→Micro 定位轉場資料表與繪製）
  const ANATOMY_REGION_SPECS = {
    head_orbit: { label: "眼周／視網膜區", ax: 210, ay: 86, upper: "額骨眉弓與眼眶上緣", lower: "上頜竇與下眼瞼", depth: ["角膜前房", "水晶體", "視網膜黃斑部"] },
    head_ent: { label: "耳鼻喉／上呼吸道", ax: 210, ay: 118, upper: "鼻咽與顎扁桃腺", lower: "喉部聲帶與氣管", depth: ["黏膜表層", "淋巴組織", "深層咽縮肌"] },
    head_dental: { label: "口腔／齒槽骨區", ax: 210, ay: 108, upper: "上頜齒槽骨", lower: "下頜骨與牙周韌帶", depth: ["牙釉質", "牙本質／牙齦", "齒槽骨與牙髓"] },
    head_face: { label: "顏面皮膚／筋膜層", ax: 210, ay: 98, upper: "額部與眼周肌群", lower: "中下臉與頸闊肌", depth: ["表皮層", "真皮網狀層", "SMAS 深層筋膜"] },
    neck_cervical: { label: "頸部／頸椎筋膜區", ax: 210, ay: 144, upper: "枕骨下緣與上頸椎", lower: "斜方肌與胸鎖乳突肌", depth: ["淺層皮膚", "深頸筋膜", "頸椎與神經根"] },
    thorax_airway: { label: "胸腔／下呼吸道", ax: 210, ay: 204, upper: "氣管主幹與喉部", lower: "橫膈膜與肺葉基底", depth: ["纖毛黏膜層", "平滑肌層", "肺泡微血管網"] },
    abdomen_gi: { label: "腹腔／消化道區", ax: 210, ay: 274, upper: "食道賁門與胃體", lower: "腸道與腸繫膜", depth: ["消化道黏膜", "黏膜下層", "固有肌層"] },
    pelvis_uro: { label: "骨盆腔／泌尿生殖區", ax: 210, ay: 334, upper: "下腹腔腹膜", lower: "骨盆底肌群與會陰", depth: ["泌尿道上皮", "平滑肌壁", "骨盆靜脈神經叢"] },
    axilla: { label: "腋窩／頂漿腺區", ax: 256, ay: 196, upper: "肩關節囊下緣", lower: "胸大肌外側緣", depth: ["腋下真皮層", "頂漿腺／汗腺層", "腋窩神經血管束"] },
    extremity_nail: { label: "肢端／甲床組織", ax: 132, ay: 328, upper: "遠端指節骨", lower: "指腹軟組織墊", depth: ["甲板表層", "甲溝軟組織", "甲母質 (Matrix)"] },
    systemic_metabolic: { label: "全身微血管／內分泌軸", ax: 210, ay: 256, upper: "中樞內分泌調控", lower: "周邊器官微循環", depth: ["血管內皮", "組織間液", "目標細胞受體"] },
    meridian_acup: { label: "經筋／穴位解剖層", ax: 210, ay: 235, upper: "近心端經筋循行", lower: "遠心端肌腱附著", depth: ["皮部淺筋膜", "經筋肌束", "深層神經血管"] }
  };

  function resolveAnatomyAnchor(bpName, params) {
    const p = params || {};
    if (p.anatomy_region && ANATOMY_REGION_SPECS[p.anatomy_region]) {
      return ANATOMY_REGION_SPECS[p.anatomy_region];
    }
    const os = String(p.organ_system || "");
    const combined = String(p.organ_label || "") + " " + String(p.anatomy_target || "") + " " + String(p.lesion_label || "");

    if (bpName === "ophthalmic_retina" || os === "ophthalmic_retina" || combined.indexOf("眼") >= 0 || combined.indexOf("黃斑") >= 0 || combined.indexOf("視網膜") >= 0) {
      return ANATOMY_REGION_SPECS.head_orbit;
    }
    if (bpName === "nail_matrix") return ANATOMY_REGION_SPECS.extremity_nail;
    if (bpName === "subdermal_curettage") return ANATOMY_REGION_SPECS.axilla;
    if (bpName === "corset_platysmaplasty" || combined.indexOf("頸") >= 0 || combined.indexOf("落枕") >= 0 || combined.indexOf("項") >= 0) {
      return ANATOMY_REGION_SPECS.neck_cervical;
    }
    if (bpName === "skin_energy" || bpName === "laser_action" || bpName === "dermal_support" || bpName === "deep_plane_facelift" || bpName === "neuromuscular" || os === "skin_barrier") {
      return ANATOMY_REGION_SPECS.head_face;
    }
    if (os === "dental_oral" || os === "dental_periodontal" || combined.indexOf("牙") >= 0 || combined.indexOf("齒") >= 0 || combined.indexOf("齲") >= 0) {
      return ANATOMY_REGION_SPECS.head_dental;
    }
    if (os === "ent_airway" || combined.indexOf("扁桃") >= 0 || combined.indexOf("咽") >= 0 || combined.indexOf("喉") >= 0 || combined.indexOf("聲帶") >= 0) {
      return ANATOMY_REGION_SPECS.head_ent;
    }
    if (os === "respiratory_mucosa") return ANATOMY_REGION_SPECS.thorax_airway;
    if (os === "gi_tract") return ANATOMY_REGION_SPECS.abdomen_gi;
    if (os === "uro_genital" || os === "uro_pelvic") return ANATOMY_REGION_SPECS.pelvis_uro;
    if (os === "tcm_special_acup" || os === "tcm_meridian") return ANATOMY_REGION_SPECS.meridian_acup;
    if (os === "joint_spine") return ANATOMY_REGION_SPECS.neck_cervical;
    if (os === "endocrine_receptor" || os === "vascular_metabolic") return ANATOMY_REGION_SPECS.systemic_metabolic;
    return ANATOMY_REGION_SPECS.head_face;
  }

  function drawAnatomicalLocatorZoom(rootCtx, bpName, params, u) {
    let macroSeq = 0;
    const tagMacro = function (attrs) {
      const copy = Object.assign({}, attrs || {});
      if (!copy["data-id"]) copy["data-id"] = "macro-loc-" + (macroSeq++);
      return copy;
    };
    const ctx = {
      rect: function (a, p) { return rootCtx.rect(tagMacro(a), p); },
      circle: function (a, p) { return rootCtx.circle(tagMacro(a), p); },
      line: function (a, p) { return rootCtx.line(tagMacro(a), p); },
      path: function (a, p) { return rootCtx.path(tagMacro(a), p); },
      group: function (a, p) { return rootCtx.group(tagMacro(a), p); },
      text: function (a, txt, p) { return rootCtx.text(tagMacro(a), txt, p); }
    };
    const spec = resolveAnatomyAnchor(bpName, params);
    const fadeOut = u <= 0.10 ? 1.0 : clampNumber(1 - (u - 0.10) / 0.04, 0, 1);
    const g = ctx.group({ opacity: fadeOut.toFixed(3) });
    ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" }, g);
    ctx.rect({ x: 24, y: 24, width: 752, height: 462, rx: 16, fill: "#1e293b", stroke: "#334155", "stroke-width": 2 }, g);

    ctx.text({ x: 52, y: 56, "font-size": 14, "font-weight": "bold", fill: "#38bdf8" }, "【解剖相對位置定位】", g);
    ctx.text({ x: 748, y: 56, "text-anchor": "end", "font-size": 12, fill: "#94a3b8" }, "由宏觀解剖切換至局部病灶", g);

    // 左側：半透明人體輪廓參考座標（去飽和中性灰藍，嚴格控制在安全區內）
    ctx.rect({ x: 56, y: 74, width: 308, height: 330, rx: 12, fill: "#0f172a", stroke: "#334155", "stroke-width": 1.5 }, g);
    const zoomScale = 1 + clampNumber(u / 0.14, 0, 1) * 0.08;
    const gSil = ctx.group({
      transform: "translate(" + spec.ax + "," + spec.ay + ") scale(" + zoomScale.toFixed(3) + ") translate(" + (-spec.ax) + "," + (-spec.ay) + ")"
    }, g);
    // 頭顱與頸部
    ctx.circle({ cx: 210, cy: 106, r: 28, fill: "#1e293b", stroke: "#475569", "stroke-width": 2 }, gSil);
    ctx.rect({ x: 196, y: 132, width: 28, height: 20, rx: 6, fill: "#1e293b", stroke: "#475569", "stroke-width": 1.5 }, gSil);
    // 軀幹與骨盆
    ctx.path({ d: "M 164 154 Q 210 146 256 154 L 246 322 Q 210 338 174 322 Z", fill: "#1e293b", stroke: "#475569", "stroke-width": 2 }, gSil);
    // 雙臂參考輪廓
    ctx.path({ d: "M 164 158 L 136 238 L 136 312", fill: "none", stroke: "#475569", "stroke-width": 12, "stroke-linecap": "round", opacity: 0.65 }, gSil);
    ctx.path({ d: "M 256 158 L 284 238 L 284 312", fill: "none", stroke: "#475569", "stroke-width": 12, "stroke-linecap": "round", opacity: 0.65 }, gSil);
    // 中線矢狀參考線
    ctx.line({ x1: 210, y1: 80, x2: 210, y2: 336, stroke: "#334155", "stroke-width": 1, "stroke-dasharray": "4 4" }, gSil);

    // 目標解剖錨點脈動光環
    const pulse = 1 + 0.18 * Math.sin(u * Math.PI * 24);
    ctx.circle({ cx: spec.ax, cy: Math.min(spec.ay, 326), r: 18 * pulse, fill: "#38bdf8", opacity: 0.22 }, gSil);
    ctx.circle({ cx: spec.ax, cy: Math.min(spec.ay, 326), r: 11, fill: "none", stroke: "#38bdf8", "stroke-width": 2 }, gSil);
    ctx.circle({ cx: spec.ax, cy: Math.min(spec.ay, 326), r: 4.5, fill: "#fde047" }, gSil);
    ctx.text({ x: 210, y: 386, "text-anchor": "middle", "font-size": 14, "font-weight": "bold", fill: "#e0f2fe" }, spec.label, g);

    // 導引線連接至右側相對位置說明卡
    ctx.line({ x1: spec.ax + 12, y1: Math.min(spec.ay, 326), x2: 392, y2: 146, stroke: "#38bdf8", "stroke-width": 1.5, "stroke-dasharray": "4 3" }, g);

    // 右側：上下方位與表淺→深層相對關係卡（全部文字 y <= 388，嚴守字幕安全區）
    ctx.rect({ x: 392, y: 74, width: 356, height: 330, rx: 12, fill: "#0f172a", stroke: "#334155", "stroke-width": 1.5 }, g);
    ctx.text({ x: 416, y: 102, "font-size": 14, "font-weight": "bold", fill: "#f1f5f9" }, "周邊構造相對方位", g);

    ctx.rect({ x: 416, y: 114, width: 308, height: 40, rx: 8, fill: "#1e293b", stroke: "#475569" }, g);
    ctx.text({ x: 430, y: 130, "font-size": 11, fill: "#94a3b8" }, "▲ 上方／近端鄰近", g);
    ctx.text({ x: 430, y: 146, "font-size": 13, "font-weight": "bold", fill: "#bae6fd" }, spec.upper, g);

    ctx.rect({ x: 416, y: 162, width: 308, height: 40, rx: 8, fill: "#1e293b", stroke: "#475569" }, g);
    ctx.text({ x: 430, y: 178, "font-size": 11, fill: "#94a3b8" }, "▼ 下方／遠端鄰近", g);
    ctx.text({ x: 430, y: 194, "font-size": 13, "font-weight": "bold", fill: "#bae6fd" }, spec.lower, g);

    ctx.text({ x: 416, y: 226, "font-size": 14, "font-weight": "bold", fill: "#f1f5f9" }, "組織深淺相對層次（由表及裡）", g);
    for (let dIdx = 0; dIdx < spec.depth.length; dIdx++) {
      const dy = 238 + dIdx * 50;
      const isDeepest = dIdx === spec.depth.length - 1;
      ctx.rect({
        x: 416 + dIdx * 12,
        y: dy,
        width: 308 - dIdx * 24,
        height: 42,
        rx: 8,
        fill: isDeepest ? "#1e3a5f" : "#1e293b",
        stroke: isDeepest ? "#38bdf8" : "#475569",
        "stroke-width": isDeepest ? 2 : 1
      }, g);
      // 專科畫面不使用阿拉伯數字（見 test_nhi400_browser_render），改用中文序號
      const CN_ORDINALS = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"];
      ctx.text({ x: 432 + dIdx * 12, y: dy + 26, "font-size": 13, "font-weight": isDeepest ? "bold" : "normal", fill: isDeepest ? "#fde047" : "#e2e8f0" }, (CN_ORDINALS[dIdx] || "・") + "、" + spec.depth[dIdx], g);
    }
  }

  function splitCaptionSegments(caption) {
    const raw = String(caption || "").trim();
    if (!raw) return [];
    const baseParts = raw.split(/[\u3002\uff01\uff1f\uff1b]+/).map(function (s) { return s.trim(); }).filter(Boolean);
    const sentences = baseParts.length > 0 ? baseParts : [raw];
    const out = [];
    for (let i = 0; i < sentences.length; i++) {
      const s = sentences[i];
      if (s.length <= 28) {
        out.push(s);
        continue;
      }
      const clauses = s.split(/[\uff0c\u3001]+/).map(function (c) { return c.trim(); }).filter(Boolean);
      if (clauses.length < 2) {
        out.push(s);
        continue;
      }
      const targetSegs = (s.length > 52 && clauses.length >= 3) ? 3 : 2;
      const targetLen = Math.ceil(s.length / targetSegs);
      let buf = "";
      let made = 0;
      for (let j = 0; j < clauses.length; j++) {
        const c = clauses[j];
        const candidate = buf ? (buf + "，" + c) : c;
        const remainingClauses = clauses.length - j - 1;
        const needMore = (targetSegs - 1) - made;
        if (buf && candidate.length > targetLen + 6 && remainingClauses >= needMore - 1 && made < targetSegs - 1) {
          out.push(buf);
          made++;
          buf = c;
        } else {
          buf = candidate;
          if (buf.length >= targetLen && remainingClauses >= needMore && made < targetSegs - 1) {
            out.push(buf);
            made++;
            buf = "";
          }
        }
      }
      if (buf) out.push(buf);
    }
    return out.length > 0 ? out : [raw];
  }

  function wrapCaptionLines(text, maxChars) {
    const s = String(text || "");
    if (s.length <= maxChars) return [s];
    const line1 = s.slice(0, maxChars);
    const rest = s.slice(maxChars);
    if (rest.length <= maxChars) return [line1, rest];
    return [line1, rest.slice(0, maxChars - 1) + "…"];
  }

  function drawSceneNarrativeOverlay(ctx, scene, u) {
    const caption = scene && typeof scene.caption === "string" ? scene.caption.trim() : "";
    const labels = scene && Array.isArray(scene.labels) ? scene.labels : [];
    if (!caption && labels.length === 0) return;

    if (caption) {
      const segs = splitCaptionSegments(caption);
      const count = segs.length;
      const segIdx = Math.min(count - 1, Math.floor(clampNumber(u, 0, 0.9999) * count));
      const segText = segs[segIdx] || "";
      const segStart = segIdx / count;
      const segLocal = clampNumber((u - segStart) * count, 0, 1);
      const fadeAlpha = clampNumber(segLocal / 0.18, 0.35, 1.0);
      const isAlertSeg = segText.indexOf("警訊") >= 0 || segText.indexOf("就醫") >= 0 || segText.indexOf("急診") >= 0 || segText.indexOf("穿孔") >= 0 || segText.indexOf("出血") >= 0;

      ctx.rect({
        x: 34, y: 414, width: 732, height: 62, rx: 10,
        fill: "#0b1324",
        stroke: isAlertSeg ? "#f59e0b" : "#334155",
        "stroke-width": isAlertSeg ? 1.8 : 1.2,
        opacity: 0.94,
        "data-subtitle": "1"
      });

      // 左側分段進度膠囊 (1/3, 2/3...)
      ctx.rect({
        x: 46, y: 424, width: 38, height: 18, rx: 5,
        fill: isAlertSeg ? "#451a03" : "#1e3a5f",
        stroke: isAlertSeg ? "#f59e0b" : "#38bdf8",
        "stroke-width": 1,
        "data-subtitle": "1"
      });
      ctx.text({
        x: 65, y: 437, "text-anchor": "middle", "font-size": 10, "font-weight": "bold",
        fill: isAlertSeg ? "#fde047" : "#93c5fd",
        "data-subtitle": "1"
      }, (segIdx + 1) + "/" + count);

      // 字幕文字（最多兩行，高對比清晰易讀）
      const lines = wrapCaptionLines(segText, 38);
      for (let li = 0; li < lines.length; li++) {
        ctx.text({
          x: 96,
          y: lines.length === 1 ? 449 : (438 + li * 21),
          "font-size": 14,
          "font-weight": isAlertSeg ? "bold" : "normal",
          fill: isAlertSeg ? "#fef08a" : "#f1f5f9",
          opacity: fadeAlpha.toFixed(3),
          "data-subtitle": "1"
        }, lines[li]);
      }
    }

    // 動態 labels 標籤列（y: 480..500，依時間軸依序點亮）
    if (labels.length > 0) {
      const shown = labels.slice(0, 4);
      const pillW = 148;
      const gap = 12;
      const totalW = shown.length * pillW + (shown.length - 1) * gap;
      const startX = (800 - totalW) / 2;
      for (let i = 0; i < shown.length; i++) {
        const lb = shown[i] || {};
        const appearAt = i * 0.22;
        const lU = clampNumber((u - appearAt) / 0.16, 0, 1);
        const op = lU > 0 ? (0.35 + 0.65 * lU) : 0.22;
        const tone = lb.tone === "warning" ? "#ef4444" : (lb.tone === "optimal" ? "#10b981" : "#38bdf8");
        const bg = lb.tone === "warning" ? "#451a03" : (lb.tone === "optimal" ? "#064e3b" : "#1e293b");
        const px = startX + i * (pillW + gap);
        ctx.rect({
          x: px, y: 480, width: pillW, height: 20, rx: 6,
          fill: bg, stroke: tone, "stroke-width": lU >= 1 ? 1.5 : 1,
          opacity: op.toFixed(3),
          "data-subtitle": "1"
        });
        ctx.text({
          x: px + pillW / 2, y: 494, "text-anchor": "middle", "font-size": 11, "font-weight": "bold",
          fill: "#f8fafc",
          opacity: op.toFixed(3),
          "data-subtitle": "1"
        }, String(lb.text || "").slice(0, 12));
      }
    }
  }

  function mount(svgEl, scenes) {
    if (!svgEl) return null;
    svgEl.setAttribute("viewBox", "0 0 800 510");

    ensureVisualDefs(svgEl);

    const scList = Array.isArray(scenes) ? scenes : [];
    const durations = scList.map(function (sc) {
      return sceneDuration(sc);
    });
    let totalDuration = 0;
    for (let i = 0; i < durations.length; i++) {
      totalDuration += durations[i];
    }

    function sceneIndexAt(t) {
      if (scList.length === 0) return 0;
      const clampedT = clampNumber(t, 0, totalDuration);
      if (clampedT >= totalDuration) return scList.length - 1;
      let acc = 0;
      for (let i = 0; i < scList.length; i++) {
        acc += durations[i];
        if (clampedT < acc) return i;
      }
      return scList.length - 1;
    }

    function renderAt(t) {
      // 清除繪圖內容但保留 <defs>（漸層與濾鏡只在 mount 時注入一次）
      Array.prototype.slice.call(svgEl.childNodes).forEach(function (node) {
        if (node.localName !== "defs") svgEl.removeChild(node);
      });
      if (scList.length === 0) return;

      const clampedT = clampNumber(t, 0, totalDuration);
      const idx = sceneIndexAt(clampedT);
      let startT = 0;
      for (let i = 0; i < idx; i++) {
        startT += durations[i];
      }
      const dur = durations[idx];
      const u = dur > 0 ? clampNumber((clampedT - startT) / dur, 0, 1) : 0;

      const scene = scList[idx];
      const bpName = scene ? scene.blueprint : "";
      const bp = blueprints[bpName];
      const params = resolveParams(bpName, scene ? scene.params : null);

      const rootG = document.createElementNS(SVG_NS, "g");
      rootG.setAttribute("class", "scene-root");
      svgEl.appendChild(rootG);

      const ctx = createCtx(rootG);

      const useMacroLocator = idx === 0 && u < 0.14 && bpName !== "contrast" && bpName !== "timeline";
      if (useMacroLocator) {
        drawAnatomicalLocatorZoom(ctx, bpName, params, u);
      } else if (bp && typeof bp.draw === "function") {
        bp.draw(ctx, params, u);
      } else {
        // 安全降級：未知模板繪製標題
        ctx.rect({ x: 0, y: 0, width: 800, height: 510, fill: "#0f172a", "data-bg": "1" });
        const titleText = scene && typeof scene.title === "string" ? scene.title : "解說畫面";
        ctx.text({ x: 400, y: 240, "text-anchor": "middle", "font-size": 22, fill: "#cfe0f5", "font-weight": "bold" }, titleText);
      }

      drawSceneNarrativeOverlay(ctx, scene, u);
    }

    function destroy() {
      while (svgEl.firstChild) {
        svgEl.removeChild(svgEl.firstChild);
      }
    }

    return {
      totalDuration: totalDuration,
      renderAt: renderAt,
      sceneIndexAt: sceneIndexAt,
      destroy: destroy
    };
  }

  const ClinicVisual = {
    blueprints: blueprints,
    PALETTE: PALETTE,
    resolveParams: resolveParams,
    sceneDuration: sceneDuration,
    mount: mount,
    motion: ClinicMotion
  };

  root.ClinicVisual = ClinicVisual;
})(typeof window !== "undefined" ? window : globalThis);
