"""Phase 73: 補 Phase 72 瀏覽器渲染與幾何安全區自動化測試。"""

from __future__ import annotations

import json
from pathlib import Path

from tests.test_visual_engine_browser import _setup_page


_SAFE_ZONE_CHECK_JS = """
() => {
  const svg = document.getElementById("testSvg");
  const svgRect = svg.getBoundingClientRect();
  const violations = [];
  const tags = new Set(["rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "text"]);
  for (const el of svg.querySelectorAll("*")) {
    const tag = el.tagName.toLowerCase();
    if (!tags.has(tag)) continue;
    if (el.closest("defs, clipPath")) continue;
    if (el.getAttribute("data-bg") === "1") continue;
    if (el.getAttribute("data-subtitle") === "1") continue;
    const cs = getComputedStyle(el);
    const op = parseFloat(el.getAttribute("opacity") ?? cs.opacity ?? "1");
    if (Number.isFinite(op) && op <= 0.01) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 0.1 && r.height <= 0.1) continue;
    const x1 = r.left - svgRect.left;
    const y1 = r.top - svgRect.top;
    const x2 = r.right - svgRect.left;
    const y2 = r.bottom - svgRect.top;
    if (x1 < 4 || x2 > 796 || y1 < 4 || y2 > 506) {
      violations.push({ tag, type: "viewbox", x1, y1, x2, y2, text: (el.textContent || "").slice(0, 20) });
    }
    if (tag === "text" && y2 > 411) {
      violations.push({ tag, type: "subtitle_zone", x1, y1, x2, y2, text: (el.textContent || "").slice(0, 20) });
    }
  }
  return violations;
}
"""


def _mount_and_seek(playwright_page, ir_dict: dict, u: float) -> None:
    payload = json.dumps(ir_dict, ensure_ascii=False)
    playwright_page.evaluate(
        """
        ([raw, uVal]) => {
          const svg = document.getElementById("testSvg");
          const ir = JSON.parse(raw);
          const ctrl = window.ClinicVisual.mount(svg, ir.scenes, { totalDurationSec: 8 });
          ctrl.renderAt(uVal * 8);
        }
        """,
        [payload, u],
    )


def test_t1_contrast_points_icons_and_safe_zone(playwright_page, tmp_path: Path):
    """T1: contrast 帶 right.points、right.icons 與 left.icon 於 u=0/0.5/1 繪製且通過安全區。"""
    console_errors, _ = _setup_page(playwright_page, tmp_path)
    points = ["穿透氣鞋襪勤換襪", "不共用拖鞋與毛巾", "依指示完成藥物療程"]
    icons = ["breathable_wear", "wash_hands", "ointment"]
    ir = {
        "topic_key": "icd-b353-tinea",
        "title": "足癬照護",
        "keywords": ["足癬", "香港腳"],
        "scenes": [
            {
                "blueprint": "contrast",
                "title": "照護對比",
                "caption": "日常應選擇透氣鞋襪並保持雙腳乾爽，避免與他人共用拖鞋或毛巾。",
                "labels": [{"text": "重點說明", "tone": "neutral"}],
                "duration_sec": 8,
                "params": {
                    "left": {
                        "title": "錯誤做法",
                        "note": "穿悶熱鞋",
                        "core_label": "反覆發作",
                        "footnote": "易傳染",
                        "icon": "no_scratch",
                    },
                    "right": {
                        "title": "正確做法",
                        "note": "透氣乾燥",
                        "footnote": "依指示完成療程",
                        "points": points,
                        "icons": icons,
                    },
                },
            }
        ],
    }

    for u in (0.0, 0.5, 1.0):
        _mount_and_seek(playwright_page, ir, u)
        texts = playwright_page.evaluate(
            """() => Array.from(document.querySelectorAll('#testSvg text')).map(e => (e.textContent || '').trim())"""
        )
        for p in points:
            assert any(p in t for t in texts), f"u={u} 缺少 point: {p}"

        # 檢查三個右側圖示：d 符合對照表、不等於 fallback、可見且中心落在對應文字卡 rect 內
        expected_icon_paths = {
            "breathable_wear": "M -7 -5 L -3 -7 L 3 -7 L 7 -5 L 9 0 L 6 2 L 5 0 L 5 7 L -5 7 L -5 0 L -6 2 L -9 0 Z",
            "wash_hands": "M -6 2 C -6 -4 0 -4 0 0 C 0 -4 6 -4 6 2 C 6 6 -6 6 -6 2 Z M -3 -6 L -3 -4 M 3 -6 L 3 -4",
            "ointment": "M -4 -6 L 4 -6 L 5 5 L -5 5 Z M -2 -8 L 2 -8 L 2 -6 L -2 -6 Z",
        }
        fallback_d = "M -5 0 L -1 4 L 6 -4"
        icon_check = playwright_page.evaluate(
            """
            ([pairs, fallbackD]) => {
              const svg = document.getElementById("testSvg");
              const texts = Array.from(svg.querySelectorAll("text"));
              const rects = Array.from(svg.querySelectorAll("rect")).filter(
                r => r.getAttribute("data-bg") !== "1" && r.getAttribute("data-subtitle") !== "1"
              );
              const paths = Array.from(svg.querySelectorAll("path"));
              const errors = [];
              for (const [pointText, iconName, expectedD] of pairs) {
                if (expectedD === fallbackD) {
                  errors.push({ iconName, reason: "expected_equals_fallback" });
                  continue;
                }
                const tEl = texts.find(e => (e.textContent || "").includes(pointText));
                if (!tEl) { errors.push({ iconName, reason: "missing_point_text" }); continue; }
                const tb = tEl.getBoundingClientRect();
                const tCx = (tb.left + tb.right) / 2;
                const tCy = (tb.top + tb.bottom) / 2;
                let cardBox = null;
                for (const r of rects) {
                  const b = r.getBoundingClientRect();
                  if (b.left <= tCx && tCx <= b.right && b.top <= tCy && tCy <= b.bottom) {
                    if (!cardBox || (b.width * b.height < cardBox.width * cardBox.height)) cardBox = b;
                  }
                }
                if (!cardBox) { errors.push({ iconName, reason: "missing_card_rect" }); continue; }

                const matched = paths.find(p => p.getAttribute("d") === expectedD);
                if (!matched) { errors.push({ iconName, reason: "missing_icon_path" }); continue; }
                const cs = getComputedStyle(matched);
                const op = parseFloat(matched.getAttribute("opacity") ?? cs.opacity ?? "1");
                const pb = matched.getBoundingClientRect();
                if ((Number.isFinite(op) && op <= 0.01) || pb.width <= 0.1 || pb.height <= 0.1) {
                  errors.push({ iconName, reason: "icon_not_visible", op, w: pb.width, h: pb.height });
                  continue;
                }
                const pCx = (pb.left + pb.right) / 2;
                const pCy = (pb.top + pb.bottom) / 2;
                if (!(cardBox.left <= pCx && pCx <= cardBox.right && cardBox.top <= pCy && pCy <= cardBox.bottom)) {
                  errors.push({ iconName, reason: "icon_outside_card_rect", pCx, pCy });
                }
              }
              return errors;
            }
            """,
            [[[points[i], icons[i], expected_icon_paths[icons[i]]] for i in range(len(icons))], fallback_d],
        )
        assert icon_check == [], f"u={u} 圖示驗證失敗: {icon_check}"

        violations = playwright_page.evaluate(_SAFE_ZONE_CHECK_JS)
        assert violations == [], f"u={u} 安全區違規: {violations}"

    # 反向保護：不帶 icons 的相同 IR 繪製時，上述三個 d 值皆不應出現
    ir_no_icons = json.loads(json.dumps(ir, ensure_ascii=False))
    del ir_no_icons["scenes"][0]["params"]["right"]["icons"]
    _mount_and_seek(playwright_page, ir_no_icons, 1.0)
    unexpected_paths = playwright_page.evaluate(
        """
        (expectedDs) => {
          const ds = new Set(expectedDs);
          return Array.from(document.querySelectorAll("#testSvg path"))
            .map(p => p.getAttribute("d"))
            .filter(d => ds.has(d));
        }
        """,
        list(expected_icon_paths.values()),
    )
    assert unexpected_paths == [], f"不帶 icons 時不應出現圖示 path: {unexpected_paths}"

    assert console_errors == []


def test_t2_timeline_red_flags_above_timeline_and_stage_notes(playwright_page, tmp_path: Path):
    """T2: timeline 帶 milestones、red_flags、stage_notes，警訊卡在時間軸之上且通過安全區。"""
    console_errors, _ = _setup_page(playwright_page, tmp_path)
    milestones = ["初期症狀", "中期照護", "追蹤期"]
    red_flags = ["大範圍紅腫請就醫", "滲液化膿盡速回診", "疼痛加劇應就診"]
    stage_notes = ["保持足部乾燥清潔", "症狀改善仍須續擦", "完成整個抗黴菌療程"]
    ir = {
        "topic_key": "icd-b353-tinea",
        "title": "足癬病程",
        "keywords": ["足癬"],
        "scenes": [
            {
                "blueprint": "timeline",
                "title": "病程與警訊",
                "caption": "即使症狀改善仍應完成抗黴菌療程，實際恢復狀況仍須由醫師評估。",
                "labels": [{"text": "重點說明", "tone": "neutral"}],
                "duration_sec": 8,
                "params": {
                    "connectors": "none",
                    "milestones": milestones,
                    "red_flags": red_flags,
                    "stage_notes": stage_notes,
                },
            }
        ],
    }

    _mount_and_seek(playwright_page, ir, 0.85)
    texts = playwright_page.evaluate(
        """() => Array.from(document.querySelectorAll('#testSvg text')).map(e => (e.textContent || '').trim())"""
    )
    for rf in red_flags:
        assert any(rf in t for t in texts), f"缺少 red_flag: {rf}"

    # 2. 警訊卡在時間軸之上：反查包圍 red_flags[0] 的 rect，比較其 y2 < milestones[0] 的 y1
    geom = playwright_page.evaluate(
        """
        ([rf0, ms0]) => {
          const svg = document.getElementById("testSvg");
          const svgRect = svg.getBoundingClientRect();
          const texts = Array.from(svg.querySelectorAll("text"));
          const rfText = texts.find(e => (e.textContent || "").includes(rf0));
          const msText = texts.find(e => (e.textContent || "").includes(ms0));
          if (!rfText || !msText) return { ok: false, reason: "missing_text" };
          const rfBox = rfText.getBoundingClientRect();
          const msBox = msText.getBoundingClientRect();
          const rfCx = (rfBox.left + rfBox.right) / 2;
          const rfCy = (rfBox.top + rfBox.bottom) / 2;
          let cardRect = null;
          for (const r of svg.querySelectorAll("rect")) {
            if (r.getAttribute("data-bg") === "1" || r.getAttribute("data-subtitle") === "1") continue;
            const b = r.getBoundingClientRect();
            if (b.left <= rfCx && rfCx <= b.right && b.top <= rfCy && rfCy <= b.bottom) {
              if (!cardRect || (b.width * b.height < cardRect.width * cardRect.height)) {
                cardRect = b;
              }
            }
          }
          if (!cardRect) return { ok: false, reason: "missing_card_rect" };
          return {
            ok: true,
            cardY2: cardRect.bottom - svgRect.top,
            milestoneY1: msBox.top - svgRect.top,
          };
        }
        """,
        [red_flags[0], milestones[0]],
    )
    assert geom["ok"], f"幾何定位失敗: {geom}"
    assert geom["cardY2"] < geom["milestoneY1"], f"警訊卡應在時間軸之上: {geom}"

    # 3. stage_notes 當期文字出現在頁首區
    note_pos = playwright_page.evaluate(
        """
        (note) => {
          const svg = document.getElementById("testSvg");
          const svgRect = svg.getBoundingClientRect();
          const el = Array.from(svg.querySelectorAll("text")).find(e => (e.textContent || "").includes(note));
          if (!el) return null;
          const r = el.getBoundingClientRect();
          return { y2: r.bottom - svgRect.top };
        }
        """,
        stage_notes[2],
    )
    assert note_pos is not None and note_pos["y2"] <= 130, f"stage_note 未出現於頁首區: {note_pos}"

    violations = playwright_page.evaluate(_SAFE_ZONE_CHECK_JS)
    assert violations == [], f"安全區違規: {violations}"
    assert console_errors == []


def test_t3_nerve_pathway_labels_and_no_subtitle_overlap(playwright_page, tmp_path: Path):
    """T3: nerve_pathway 四個標籤出現且紅框不與字幕框重疊，並通過安全區檢查。"""
    console_errors, _ = _setup_page(playwright_page, tmp_path)
    origin_label = "脊髓神經節"
    region_label = "單側胸腹皮節"
    lesion_label = "帶狀群聚水泡"
    step_labels = ["病毒潛伏神經節", "沿感覺神經擴散", "單側帶狀水泡"]
    ir = {
        "topic_key": "icd-b029-herpes-zoster",
        "title": "帶狀皰疹機轉",
        "keywords": ["帶狀皰疹"],
        "scenes": [
            {
                "blueprint": "nerve_pathway",
                "title": "帶狀皰疹機轉",
                "caption": "水痘病毒潛伏於脊髓神經節，免疫力下降時沿單側感覺神經擴散成水泡。",
                "labels": [{"text": "重點說明", "tone": "neutral"}],
                "duration_sec": 8,
                "params": {
                    "nerve": "dermatome_thoracic",
                    "origin_label": origin_label,
                    "region_label": region_label,
                    "lesion_label": lesion_label,
                    "step_labels": step_labels,
                },
            }
        ],
    }

    _mount_and_seek(playwright_page, ir, 0.85)
    texts = playwright_page.evaluate(
        """() => Array.from(document.querySelectorAll('#testSvg text')).map(e => (e.textContent || '').trim())"""
    )
    for lbl in [origin_label, region_label, lesion_label, *step_labels]:
        assert any(lbl in t for t in texts), f"缺少標籤: {lbl}"

    # 2. region_label 與 lesion_label 所在紅框不與字幕框重疊
    overlap_check = playwright_page.evaluate(
        """
        ([regionLbl, lesionLbl]) => {
          const svg = document.getElementById("testSvg");
          const svgRect = svg.getBoundingClientRect();
          const subRects = Array.from(svg.querySelectorAll('rect[data-subtitle="1"]'));
          if (subRects.length === 0) return { ok: false, reason: "missing_subtitle_rect" };
          const subBox = subRects.reduce((a, b) =>
            a.getBoundingClientRect().width >= b.getBoundingClientRect().width ? a : b
          ).getBoundingClientRect();
          const subY1 = subBox.top - svgRect.top;

          const texts = Array.from(svg.querySelectorAll("text"));
          const results = [];
          for (const target of [regionLbl, lesionLbl]) {
            const tEl = texts.find(e => (e.textContent || "").includes(target));
            if (!tEl) return { ok: false, reason: "missing_" + target };
            const tb = tEl.getBoundingClientRect();
            const cx = (tb.left + tb.right) / 2;
            const cy = (tb.top + tb.bottom) / 2;
            let box = null;
            for (const r of svg.querySelectorAll("rect")) {
              if (r.getAttribute("data-bg") === "1" || r.getAttribute("data-subtitle") === "1") continue;
              const b = r.getBoundingClientRect();
              if (b.left <= cx && cx <= b.right && b.top <= cy && cy <= b.bottom) {
                if (!box || (b.width * b.height < box.width * box.height)) box = b;
              }
            }
            const boxY2 = (box ? box.bottom : tb.bottom) - svgRect.top;
            results.push({ target, boxY2, subY1 });
          }
          return { ok: true, results };
        }
        """,
        [region_label, lesion_label],
    )
    assert overlap_check["ok"], f"幾何定位失敗: {overlap_check}"
    for item in overlap_check["results"]:
        assert item["boxY2"] < item["subY1"], f"{item['target']} 紅框與字幕框重疊: {item}"

    violations = playwright_page.evaluate(_SAFE_ZONE_CHECK_JS)
    assert violations == [], f"安全區違規: {violations}"
    assert console_errors == []


def test_t4_timeline_misnamed_steps_silently_falls_back_to_default_current_behavior(playwright_page, tmp_path: Path):
    """T4（現況測試，非期望行為）：timeline 誤傳 steps（正確為 milestones）時靜默落回預設里程碑。"""
    from src.visual.blueprints import BLUEPRINTS

    console_errors, _ = _setup_page(playwright_page, tmp_path)
    custom_steps = ["自訂階段甲", "自訂階段乙", "自訂階段丙"]
    default_milestones = BLUEPRINTS["timeline"]["defaults"]["milestones"]
    ir = {
        "topic_key": "icd-b353-tinea",
        "title": "足癬病程",
        "keywords": ["足癬"],
        "scenes": [
            {
                "blueprint": "timeline",
                "title": "病程與警訊",
                "caption": "即使症狀改善仍應完成抗黴菌療程，實際恢復狀況仍須由醫師評估。",
                "labels": [{"text": "重點說明", "tone": "neutral"}],
                "duration_sec": 8,
                "params": {
                    "connectors": "none",
                    "steps": custom_steps,
                },
            }
        ],
    }

    _mount_and_seek(playwright_page, ir, 0.85)
    texts = playwright_page.evaluate(
        """() => Array.from(document.querySelectorAll('#testSvg text')).map(e => (e.textContent || '').trim())"""
    )
    for s in custom_steps:
        assert not any(s in t for t in texts), f"現況應忽略誤傳的 steps: {s}"
    assert any(default_milestones[0] in t for t in texts), (
        f"現況應靜默落回預設里程碑 {default_milestones[0]}"
    )
    assert console_errors == []
