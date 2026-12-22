"""循環匯入回歸測試。

背景：`src.api.routes.query` 與 `src.visual.reel_script` 曾互相匯入
`deep_mask_prices`，導致 daily-refresh 在匯入階段就失敗（2026-11-25 修正於
commit 764fa13，改由 `src.utils.price_mask` 提供）。

測試方式：每個 `src/` 模組各自在新的 Python 行程中匯入。循環匯入與匯入順序
有關，同一行程內依序匯入可能掩蓋問題，因此逐行程檢查。

判定：只把「循環匯入」（`partially initialized module` / `circular import`）
視為失敗。其他 ImportError（例如本機缺少 playwright、外部 infra 套件）不在
本測試範圍內，略過即可。
"""

from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = PROJECT_ROOT / "src"

_CIRCULAR_MARKERS = ("partially initialized module", "circular import")
_IMPORT_TIMEOUT_SECONDS = 120


def _module_names() -> list[str]:
    names: list[str] = []
    for path in sorted(SRC_ROOT.rglob("*.py")):
        rel = path.relative_to(PROJECT_ROOT).with_suffix("")
        parts = list(rel.parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if not parts:
            continue
        names.append(".".join(parts))
    return names


def _import_in_fresh_process(module: str, db_path: Path) -> tuple[str, str]:
    """回傳 (模組名, 失敗訊息)；成功或非循環錯誤時訊息為空字串（循環錯誤才回傳）。"""
    env = dict(os.environ)
    # 匯入不應碰到正式 clinic.db；指向暫存路徑以防萬一。
    env["CLINICBRAIN_DB_PATH"] = str(db_path)
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    code = f"import importlib; importlib.import_module({module!r})"
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=_IMPORT_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return module, f"匯入逾時（>{_IMPORT_TIMEOUT_SECONDS}s）"
    if proc.returncode == 0:
        return module, ""
    stderr = proc.stderr or ""
    if any(marker in stderr for marker in _CIRCULAR_MARKERS):
        last_line = stderr.strip().splitlines()[-1] if stderr.strip() else "(無 stderr)"
        return module, last_line
    return module, ""


@pytest.fixture(scope="module")
def import_results(tmp_path_factory) -> dict[str, str]:
    db_path = tmp_path_factory.mktemp("import_cycles") / "nonexistent.db"
    modules = _module_names()
    assert modules, "找不到任何 src/ 模組，請確認 SRC_ROOT 路徑"
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda m: _import_in_fresh_process(m, db_path), modules))
    return {module: message for module, message in results if message}


def test_no_circular_imports_in_src(import_results: dict[str, str]) -> None:
    """src/ 下任何模組都不應在匯入時出現循環匯入。"""
    if import_results:
        details = "\n".join(f"  - {m}: {msg}" for m, msg in sorted(import_results.items()))
        pytest.fail(f"偵測到循環匯入：\n{details}")


def test_deep_mask_prices_importable_from_both_homes() -> None:
    """`deep_mask_prices` 的兩個常見匯入路徑都要能用，且指向同一函式。"""
    from src.api.routes.query import deep_mask_prices as from_query
    from src.utils.price_mask import deep_mask_prices as from_util

    assert from_query is from_util
