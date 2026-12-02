"""Small checks of the rules that are easy to break and cost the most when wrong (no network needed).
    .venv/bin/python -m pytest -q tests"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pfal_twin import planting, store, thingsboard as tb, tuya_meter as T  # noqa: E402

TZ = "Asia/Bangkok"


# ---------------------------------------------------------------- electricity: kWh per day from the meter's counter
def test_daily_energy_splits_by_day_and_survives_a_counter_reset():
    t = pd.to_datetime(["2026-11-20 00:00", "2026-11-20 12:00", "2026-11-21 00:00", "2026-11-21 06:00",
                        "2026-11-21 07:00", "2026-11-22 00:00"]).tz_localize(TZ)
    counter = pd.Series([100.0, 150.0, 200.0, 230.0, 5.0, 75.0], index=t)        # reset to ~0 at 07:00 on the 21st
    days = T.daily_energy(counter)
    assert days[pd.Timestamp("2026-11-20", tz=TZ)] == pytest.approx(100.0)
    assert (days >= 0).all()                                                     # a reset never gives a negative day


def test_daily_energy_needs_two_readings():
    one = pd.Series([1.0], index=pd.DatetimeIndex([pd.Timestamp("2026-11-20 10:00", tz=TZ)]))
    assert T.daily_energy(one).empty


def test_offline_meter_is_refused():
    m = T.TuyaMeter.__new__(T.TuyaMeter)
    m.status = lambda: {"_online": False, "total_forward_energy": 100}
    with pytest.raises(RuntimeError):
        m.read()
    m.status = lambda: {"_online": True, "total_forward_energy": 100}
    assert m.read()["energy"] == pytest.approx(1.0)


# ---------------------------------------------------------------- planting sheet -> trays in use
HEAD = "round,crop,sown,tier,tray_from,tray_to,holes,on_tray,off_tray,harvest_plan,harvest_actual,status,check,transplanted"
ROWS = [
    "R1,green oak,2026-10-15,2,1,2,36,2026-10-29,2026-11-26,2026-11-26,,,ok,2026-10-29",            # overdue, not harvested
    "R1,red oak,2026-10-15,2,3,3,18,2026-10-29,2026-11-27,2026-11-26,2026-11-27,,ok,2026-10-29",     # harvested 27 Nov
    "R1,kale,2026-10-15,3,1,1,18,2026-10-29,2026-11-24,2026-12-10,,,ok,2026-10-29",                  # moved / discarded 24 Nov
    "R1,kale,2026-10-15,4,5,5,18,2026-11-24,2026-12-10,2026-12-10,,,ok,2026-10-29",                  # ... now here
]


@pytest.fixture
def rounds(monkeypatch):
    class R:
        text = "\n".join([HEAD] + ROWS)
        content = text.encode()
        def raise_for_status(self): pass
    monkeypatch.setattr(planting.requests, "get", lambda *a, **k: R())
    return planting.load()


def test_tray_map_keeps_overdue_drops_harvested_and_moved(rounds):
    g = planting.tray_map(rounds, "2026-11-30").set_index(["tier", "tray"])
    assert g.loc[(2, 1), "crop"] == "green oak" and g.loc[(2, 1), "days_left"] < 0    # still there until harvested
    assert g.loc[(2, 3), "n"] == 0                                                        # harvested
    assert g.loc[(3, 1), "n"] == 0 and g.loc[(4, 5), "crop"] == "kale"                    # moved
    assert (g["n"] <= 1).all()


def test_moved_plants_keep_their_transplant_date(rounds):
    moved = rounds[(rounds["tier"] == 4)].iloc[0]
    assert moved["transplanted"] == pd.Timestamp("2026-10-29")


# ---------------------------------------------------------------- store: which copy the web app takes
def test_sync_takes_the_newer_of_database_and_branch(monkeypatch):
    monkeypatch.setattr(store, "sync_from_db", lambda: dict(action="up-to-date (database)", local={"updated_at": "2026-11-27"}))
    monkeypatch.setattr(store, "sync_from_github", lambda: dict(action="downloaded", local={"updated_at": "2026-12-02"}))
    monkeypatch.setattr(store, "remote_manifest", lambda: {"updated_at": "2026-12-02"})
    assert "behind" in store.sync()["action"]
    monkeypatch.setattr(store, "remote_manifest", lambda: {"updated_at": "2026-11-01"})
    assert store.sync()["action"] == "up-to-date (database)"


def test_merge_into_store_keeps_each_sample_once(tmp_path):
    p = tmp_path / "long.parquet"
    a = pd.DataFrame({"ts": pd.to_datetime(["2026-12-01 10:00"]).tz_localize(TZ), "device": "pm", "key": "power", "value": [1.0]})
    tb.merge_into_store(a, p)
    out = tb.merge_into_store(pd.concat([a, a.assign(key="energy")]), p)
    assert len(out) == 2


def test_only_plain_key_names_are_requested():
    asked = []

    class C:
        def keys(self, _): return ["xy_md_20_t", "x'); DROP TABLE iot_long; --", "bad`col"]
        def timeseries(self, i, ks, a, b): asked.extend(ks); return pd.DataFrame()
    tb.fetch_history(C(), "2026-12-01", "2026-12-01 01:00", devices={"gw": tb.DEVICES["gw"]}, keys={"gw": None},
                     pause_s=0, verbose=False)
    assert asked == ["xy_md_20_t"]
