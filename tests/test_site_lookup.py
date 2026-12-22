import sqlite3

import httpx
import pytest

from src.scraper import site_lookup as sl


def _conn():
    return sqlite3.connect(":memory:")


def _client(results):
    def handler(request):
        assert request.headers["Authorization"] == "Bearer TEST-KEY"
        return httpx.Response(200, json={"results": results})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_excluded_hosts_and_government_are_not_candidates():
    assert not sl.is_candidate_official_host("https://mydent.tw/dc/1")
    assert not sl.is_candidate_official_host("https://www.facebook.com/x")
    assert not sl.is_candidate_official_host("https://www.cip.gov.tw/data/x.pdf")
    assert sl.is_candidate_official_host("https://www.hohodental.com.tw/")


def test_homepage_only_rule():
    assert sl.is_homepage_like("https://www.dentco.tw/")
    assert sl.is_homepage_like("https://www.dentco.tw/index")
    assert not sl.is_homepage_like("https://www.dentco.tw/clinic/3735051414/privacy")
    assert not sl.is_homepage_like("https://www.centurydental.com.tw/%e7%b7%9a%e4%b8%8a%e9%a0%90%e7%b4%84")
    assert not sl.is_homepage_like("https://www.pristine-dental-tpe.com/news/details.php?id=1")
    assert not sl.is_homepage_like("https://x.com/a/b.pdf")


def test_name_must_appear_in_title_or_snippet():
    results = [{"url": "https://www.other.com.tw/", "title": "別家牙醫", "snippet": "無關內容"}]
    assert sl.pick_candidate(results, "璞真牙醫診所") is None
    results = [{"url": "https://www.pristine.com.tw/", "title": "璞真牙醫診所｜首頁", "snippet": ""}]
    assert sl.pick_candidate(results, "璞真牙醫診所") == "https://www.pristine.com.tw/"


def test_first_valid_candidate_is_chosen_and_cached():
    conn = _conn()
    results = [
        {"url": "https://mydent.tw/dc/1", "title": "好好牙醫診所", "snippet": ""},
        {"url": "https://www.hohodental.com.tw/", "title": "好好牙醫診所｜首頁", "snippet": ""},
    ]
    url = sl.lookup_clinic_site(conn, "好好牙醫診所", api_key="TEST-KEY", client=_client(results))
    assert url == "https://www.hohodental.com.tw/"
    again = sl.lookup_clinic_site(conn, "好好牙醫診所", api_key="TEST-KEY", client=_client([]))
    assert again == url


def test_not_found_is_recorded():
    conn = _conn()
    url = sl.lookup_clinic_site(conn, "無名牙醫診所", api_key="TEST-KEY", client=_client([{"url": "https://mydent.tw/", "title": "無名"}]))
    assert url is None
    assert conn.execute("SELECT status FROM clinic_site_lookup").fetchone()[0] == "not_found"


def test_shared_host_invalidated_for_all_clinics_on_that_host():
    conn = _conn()
    conn.execute(sl.SCHEMA)
    conn.executemany(
        "INSERT INTO clinic_site_lookup VALUES (?, ?, '2026-12-04T00:00:00', 'found')",
        [("甲牙醫診所", "https://cip.example.gov.tw/"), ("乙牙醫診所", "https://cip.example.gov.tw/"), ("丙牙醫診所", "https://ok.tw/")],
    )
    assert sl.invalidate_shared_hosts(conn) == 2
    rows = dict(conn.execute("SELECT clinic_name, status FROM clinic_site_lookup").fetchall())
    assert rows["甲牙醫診所"] == "shared_host" and rows["乙牙醫診所"] == "shared_host"
    assert rows["丙牙醫診所"] == "found"


def test_daily_limit_enforced(monkeypatch):
    conn = _conn()
    monkeypatch.setattr(sl, "DAILY_LIMIT", 2)
    for i in range(2):
        sl.lookup_clinic_site(conn, f"診所{i}", api_key="TEST-KEY", client=_client([]))
    with pytest.raises(sl.LookupBudgetExceeded):
        sl.lookup_clinic_site(conn, "診所X", api_key="TEST-KEY", client=_client([]))


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        sl.lookup_clinic_site(_conn(), "診所", api_key="", client=_client([]))
