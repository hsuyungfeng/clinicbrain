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


def test_job_sites_excluded() -> None:
    assert _is_valid_clinic_url("https://www.104.com.tw/company/123") is False
    assert _is_valid_clinic_url("https://www.1111.com.tw/job/456") is False


def test_directory_sites_excluded() -> None:
    assert _is_valid_clinic_url("https://www.tmip.com.tw/clinic/123") is False
    assert _is_valid_clinic_url("https://www.mainpi.com/hospital/456") is False


def test_platform_hosted_clinic_pages_excluded() -> None:
    assert _is_valid_clinic_url("https://wroom.vision.com.tw/MainPage/ClinicInfo.aspx?CliID=x") is False


def test_novmedical_excluded() -> None:
    assert _is_valid_clinic_url("https://novmedical.com/location-detail/") is False


def test_directory_and_content_sites_excluded() -> None:
    assert _is_valid_clinic_url("https://www.5914.com.tw/clinic/1") is False
    assert _is_valid_clinic_url("https://udnhealth-hd.com/article/2") is False
    assert _is_valid_clinic_url("https://pinmed.co/doctor/3") is False
