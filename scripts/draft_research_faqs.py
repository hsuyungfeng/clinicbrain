#!/usr/bin/env python3
"""Phase 78 CLI：從證據包 JSON 產生白話 FAQ 草稿（JSON + Markdown，不寫入資料庫）。

範例：
    .venv/bin/python scripts/draft_research_faqs.py \
        --input evidence_pack.json \
        --out-json out/draft.json \
        --out-md out/draft.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.research.faq_draft import draft_faqs_from_evidence_pack, save_draft_outputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="從 Phase 77 證據包產生白話 FAQ 草稿（無寫入 DB）")
    parser.add_argument("--input", required=True, help="證據包 JSON 路徑")
    parser.add_argument("--out-json", required=True, help="輸出草稿 JSON 路徑")
    parser.add_argument("--out-md", default=None, help="輸出草稿 Markdown 路徑（預設與 out-json 同名 .md）")
    parser.add_argument("--max-faqs", type=int, default=5, help="最多產生幾題（預設 5）")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    in_path = Path(args.input)
    evidence_pack = json.loads(in_path.read_text(encoding="utf-8"))
    result = draft_faqs_from_evidence_pack(evidence_pack, max_faqs=args.max_faqs)
    md_path = args.out_md or str(Path(args.out_json).with_suffix(".md"))
    save_draft_outputs(result, args.out_json, md_path)
    print(
        f"完成：通過 {len(result['faqs'])} 題、丟棄 {len(result['discarded'])} 題"
        f"（JSON: {args.out_json}, MD: {md_path}）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
