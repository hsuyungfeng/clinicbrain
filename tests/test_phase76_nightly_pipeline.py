"""Phase 76A 測試：夜間全自動管路（gap_check 前置、保留時間窗、always_run、動態 Qwen4 模型）。"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.batch.runner import (
    _BATCH_STAGES,
    BatchConfig,
    BatchContext,
    BatchStage,
    run_batch,
)
from src.batch.run_log import RunLogger
from src.pageindex import llm_client
from src.visual.reel_script import generate_reel_script


def test_batch_config_defaults_preserved():
    cfg = BatchConfig(seed_path=Path("seed.json"), snapshot_dir=Path("snaps"))
    assert cfg.enable_visual_autodraft is False
    assert cfg.skip_video_render is True
    assert cfg.max_visual_autodraft == 5
    assert cfg.visual_reserved_seconds == 600.0


def test_batch_stages_order_and_always_run():
    names = [s.name for s in _BATCH_STAGES]
    assert names.index("gap_check") < names.index("plan_faq")
    video_stage = next(s for s in _BATCH_STAGES if s.name == "video_render")
    assert video_stage.always_run is True


def test_llm_budget_exhausted_behavior():
    clock_val = [0.0]
    cfg_off = BatchConfig(
        seed_path=Path("s.json"),
        snapshot_dir=Path("sn"),
        time_budget_seconds=100.0,
        enable_visual_autodraft=False,
        visual_reserved_seconds=20.0,
    )
    ctx_off = BatchContext(
        conn=MagicMock(),
        cfg=cfg_off,
        llm_call=lambda p: "",
        health_check=lambda: None,
        logger=MagicMock(),
        clock=lambda: clock_val[0],
        start_time=0.0,
    )
    clock_val[0] = 85.0
    assert ctx_off.llm_budget_exhausted() is False
    clock_val[0] = 100.0
    assert ctx_off.llm_budget_exhausted() is True

    cfg_on = BatchConfig(
        seed_path=Path("s.json"),
        snapshot_dir=Path("sn"),
        time_budget_seconds=100.0,
        enable_visual_autodraft=True,
        visual_reserved_seconds=20.0,
    )
    ctx_on = BatchContext(
        conn=MagicMock(),
        cfg=cfg_on,
        llm_call=lambda p: "",
        health_check=lambda: None,
        logger=MagicMock(),
        clock=lambda: clock_val[0],
        start_time=0.0,
    )
    clock_val[0] = 79.0
    assert ctx_on.llm_budget_exhausted() is False
    clock_val[0] = 80.0
    assert ctx_on.llm_budget_exhausted() is True
    assert ctx_on.budget_exhausted() is False


def test_video_render_always_run_on_early_exit(isolated_conn, tmp_path: Path, monkeypatch):
    """前面階段因 health_check 失敗早退時，always_run=True 的 video_render 仍會執行。"""
    import src.batch.runner as runner_mod

    called = {"video_render": 0}
    orig_stages = runner_mod._BATCH_STAGES

    def fake_video_render(ctx: BatchContext) -> bool:
        called["video_render"] += 1
        return False

    patched_stages = tuple(
        BatchStage(s.name, fake_video_render if s.name == "video_render" else s.run, always_run=s.always_run)
        for s in orig_stages
    )
    monkeypatch.setattr(runner_mod, "_BATCH_STAGES", patched_stages)

    seed_file = tmp_path / "seed.json"
    seed_file.write_text('{"schema_version": 1, "topics": [], "tree_procedure_names": {}}', encoding="utf-8")
    cfg = BatchConfig(
        seed_path=seed_file,
        snapshot_dir=tmp_path / "snaps",
        skip_faq=False,
        skip_trees=True,
        enable_soap_distill=False,
    )

    def fail_health():
        from src.pageindex.llm_client import LocalLLMUnavailableError
        raise LocalLLMUnavailableError("llm_down")

    summary = run_batch(
        isolated_conn,
        cfg,
        llm_call=lambda p: "[]",
        health_check=fail_health,
        logger=RunLogger(tmp_path / "logs", echo=False),
    )
    assert summary.status == "llm_unavailable"
    assert called["video_render"] == 1


def test_get_active_model_id_and_reel_script_fallback(isolated_conn, monkeypatch):
    """get_active_model_id 查無模型時回傳 None，reel_script 優雅降級為 fallback。"""
    import src.visual.reel_script as rs_mod

    monkeypatch.setattr(llm_client, "_ensure_llm_healthy", lambda timeout=5: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setattr(rs_mod, "_load_asset_row", lambda conn, key: ("測試療程", {"scenes": []}, {}))
    assert llm_client.get_active_model_id() is None

    script = generate_reel_script(
        isolated_conn,
        topic_key="test-topic",
    )
    assert script.source == "fallback"


def test_remotion_fallback_when_unavailable_or_cli_fails(tmp_path: Path, monkeypatch, caplog):
    """76C: 缺 npx/node_modules 或 Remotion CLI 非零退出時均應記 warning 並回傳 False 觸發 legacy 降級。"""
    import subprocess
    from types import SimpleNamespace
    import src.visual.video_queue as vq

    out_mp4 = tmp_path / "out.mp4"
    bundle = {"title": "測試衛教", "ir_json": {"scenes": [{"id": "s1", "title": "步驟一", "duration_sec": 6}]}}

    # Case 1: 缺少 npx
    monkeypatch.setattr(vq.shutil, "which", lambda cmd: None)
    with caplog.at_level("WARNING"):
        assert vq._try_render_remotion(bundle, out_mp4, "landscape") is False
    assert any("remotion_unavailable_fallback_legacy" in r.message for r in caplog.records)

    # Case 2: npx 存在但 CLI 回傳非 0
    caplog.clear()
    monkeypatch.setattr(vq.shutil, "which", lambda cmd: "/usr/bin/npx")
    orig_is_dir = Path.is_dir
    monkeypatch.setattr(Path, "is_dir", lambda self: True if self.name == "node_modules" else orig_is_dir(self))
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=1, stderr="boom"))
    with caplog.at_level("WARNING"):
        assert vq._try_render_remotion(bundle, out_mp4, "landscape") is False
    assert any("remotion_render_failed_fallback_legacy" in r.message for r in caplog.records)

