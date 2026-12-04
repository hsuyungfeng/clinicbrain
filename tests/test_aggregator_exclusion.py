"""多科別聚合站排除：kanzhen.tw 及其子網域不得進入候選清單。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_web_research_batch import _is_valid_clinic_url  # noqa: E402


def test_kanzhen_root_excluded() -> None:
    assert _is_valid_clinic_url("https://kanzhen.tw/衛教") is False


def test_kanzhen_subdomain_excluded() -> None:
    assert _is_valid_clinic_url("https://www.kanzhen.tw/tag/x") is False


def test_clinic_own_site_still_allowed() -> None:
    assert _is_valid_clinic_url("https://example-dental.com.tw/service") is True
