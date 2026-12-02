"""PFAL electricity meter (Tuya) read through the Tuya *device sharing* API - the one Home Assistant uses - with the
team's own app account (a member of the "PFAL" home), because the official cloud-project route only sees devices of the
home owner.

One-time login (scripts/tuya_login.py): the app account's User Code + a QR code scanned in the Tuya app -> a token
(access + refresh). The token is kept in the SIS PFAL database (store_meta, name='tuya_token') so every run - GitHub
Actions or a laptop - can use it and write back the refreshed one, and in .streamlit/tuya_token.json (git-ignored) as a
local copy for when the database is unreachable. It is never printed.

    meter = TuyaMeter.from_store()      # token from the database
    meter.status()                      # raw Tuya data points of the breaker
    meter.read()                        # {"power": 4118.0, "power_a": 1255.0, ..., "energy": 20.55, "temp": 38.0}

The meter is a Tuya "3P4W WiFi Photovoltaic smart meter" (100 A; reported as category dlq / Breaker) measuring
current through three clamp-on CTs (terminals I1, I2, I3); photo: docs/photos/electrical/ (local, not in git). Each phase_x data point is 8 bytes: voltage (2 bytes, 0.1 V),
current (3 bytes, mA), active power (3 bytes, W). total_forward_energy counts 0.01 kWh (checked against the measured
power: +16 counts in 2.6 min at 4.1 kW). Stored in the database as device "pm" (see docs/DATA_DICTIONARY.md).
"""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path

import pandas as pd

from .sqlapi import SqlApi, load_credentials  # noqa: F401  (credentials for the database that holds the token)

# Home Assistant's public client of the Tuya device-sharing API (from its open-source Tuya integration): Tuya issues
# these clients to integrators only, so this is the one available. The app shows the link as "Home Assistant".
CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
SCHEMA = "haauthorize"
QR_PREFIX = "tuyaSmart--qrLogin?token="
TOKEN_ROW = "tuya_token"
DEVICE = "pm"                     # device name of the meter in the database
TZ = "Asia/Bangkok"
ENERGY_PER_COUNT = 0.01           # kWh per count of total_forward_energy
METRICS = ["power", "power_a", "power_b", "power_c", "voltage_a", "voltage_b", "voltage_c", "current_a", "current_b",
           "current_c", "energy", "temp", "leakage", "fault", "switch"]
# Readings are kept with the sensors: GitHub Actions (scripts/meter_once.py) merges them into the raw store, so they become
# pm.* columns of the 10-min table and reach the database and branch `data` like everything else.
# What each phase feeds (PFAL panel, breaker numbers; team, 17 Nov 2026). Breakers 19/21/23 only feed the meter's voltage
# inputs (V1-V3); its CTs read the whole panel (the LED circuit 22 and the AC on 18/20 show up in its phases).
# Left / right = facing the two indoor AC units: with only the right one running, L1 read 1.3 kW and L3 ~0 (17 Nov).
PHASES = {"a": dict(line="L1", colour="น้ำตาล", short="ปลั๊ก + แอร์ขวา", loads="ปลั๊กไฟในห้อง (2) + แอร์ตัวขวา (20)"),
          "b": dict(line="L2", colour="ดำ", short="LED ชั้นปลูก", loads="ไฟ LED ชั้นปลูก (22)"),
          "c": dict(line="L3", colour="เทา", short="ไฟห้อง + แอร์ซ้าย", loads="แสงสว่างในห้อง (1) + แอร์ตัวซ้าย (18)")}
LOCAL_TOKEN = Path(__file__).resolve().parents[1] / ".streamlit" / "tuya_token.json"


def tuya_settings() -> dict:
    """[tuya] from the environment (TUYA_USER_CODE, TUYA_DEVICE_ID) or .streamlit/secrets.toml / Streamlit secrets."""
    import os
    out = {"user_code": os.environ.get("TUYA_USER_CODE", ""), "device_id": os.environ.get("TUYA_DEVICE_ID", "")}
    if out["user_code"] and out["device_id"]:
        return out
    try:
        import streamlit as st
        sec = dict(st.secrets["tuya"])
    except Exception:
        from .sqlapi import SECRETS
        import toml
        sec = toml.load(SECRETS).get("tuya", {}) if SECRETS.exists() else {}
    return {k: out[k] or sec.get(k, "") for k in out}


def save_token(db: SqlApi | None, info: dict) -> bool:
    """Local copy always (when the folder exists, i.e. on a laptop); the database when reachable. True if the database took it."""
    if LOCAL_TOKEN.parent.exists():
        LOCAL_TOKEN.write_text(json.dumps(info))
        LOCAL_TOKEN.chmod(0o600)
    if db is None:
        return False
    js = json.dumps(info).replace("\\", "\\\\").replace("'", "''")
    try:
        db.execute(f"REPLACE INTO store_meta (name, value) VALUES ('{TOKEN_ROW}', '{js}')")
        return True
    except Exception:
        return False


def load_token(db: SqlApi | None) -> dict | None:
    """The newest of the database copy and the local copy (both carry the time `t` the token was issued)."""
    found = []
    if db is not None:
        try:
            rows = db.select(f"SELECT value FROM store_meta WHERE name = '{TOKEN_ROW}'")
            found += [json.loads(rows[0]["value"])] if rows else []
        except Exception:
            pass
    if LOCAL_TOKEN.exists():
        found.append(json.loads(LOCAL_TOKEN.read_text()))
    return max(found, key=lambda i: i.get("t", 0)) if found else None


class TuyaMeter:
    def __init__(self, info: dict, user_code: str, device_id: str, db: SqlApi | None = None):
        from tuya_sharing import Manager, SharingTokenListener

        outer = self

        class _Saver(SharingTokenListener):           # the SDK refreshes the access token itself; keep the new one
            def update_token(self, token_info: dict):
                outer.info.update(token_info)
                save_token(outer.db, outer.info)      # local copy always; the database too when there is one

        self.info, self.db, self.device_id = dict(info), db, device_id
        self.manager = Manager(CLIENT_ID, user_code, info["terminal_id"], info["endpoint"], info, _Saver())

    @classmethod
    def from_store(cls, db: SqlApi | None = None) -> "TuyaMeter":
        db = db or SqlApi.from_secrets(read_only=False)
        info = load_token(db)
        if not info:
            raise RuntimeError("no Tuya token in the database: run scripts/tuya_login.py once")
        s = tuya_settings()
        return cls(info, s["user_code"], s["device_id"], db)

    def devices(self) -> dict:
        self.manager.update_device_cache()
        return self.manager.device_map

    def status(self) -> dict:
        """Raw data points of the meter (code -> value) and when they were read."""
        dev = self.devices().get(self.device_id)
        if dev is None:
            raise RuntimeError(f"meter {self.device_id} not among the account's devices")
        return dict(dev.status, _online=dev.online, _read_at=time.time())

    def read(self) -> dict:
        """Decoded readings (W, V, A, kWh, degC) of the meter right now. Offline, Tuya still returns the last known
        values: refuse them rather than store them as a new reading."""
        st = self.status()
        if not st["_online"]:
            raise RuntimeError("meter offline (no Wi-Fi?): Tuya only has its last known values")
        return decode(st)

    def keep_alive(self, margin_s: int = 1200):
        """Renew the token ahead of time. The access token lives 2 h and the SDK renews it only within its last minute,
        signing the renewal with the access token itself - once it has expired the login is lost (new QR scan). So when
        less than `margin_s` is left, mark it expired: the next request renews it while it is still valid."""
        api = self.manager.customer_api
        if api.token_info.expire_time - time.time() * 1000 < margin_s * 1000:
            api.token_info.expire_time = 0

    @property
    def token_left_s(self) -> float:
        return self.manager.customer_api.token_info.expire_time / 1000 - time.time()


def decode(st: dict) -> dict:
    """Raw data points of the 3-phase breaker -> metric -> value (the metric names used in the database)."""
    out = {}
    for ph in "abc":
        raw = st.get(f"phase_{ph}")
        if not raw:
            continue
        b = base64.b64decode(raw)
        out[f"voltage_{ph}"] = int.from_bytes(b[0:2], "big") / 10
        out[f"current_{ph}"] = int.from_bytes(b[2:5], "big") / 1000
        out[f"power_{ph}"] = float(int.from_bytes(b[5:8], "big"))
    if any(k.startswith("power_") for k in out):
        out["power"] = sum(v for k, v in out.items() if k.startswith("power_"))
    if st.get("total_forward_energy") is not None:
        out["energy"] = st["total_forward_energy"] * ENERGY_PER_COUNT
    for src, dst in (("temp_current", "temp"), ("leakage_current", "leakage"), ("fault", "fault")):
        if st.get(src) is not None:
            out[dst] = float(st[src])
    if "switch" in st:
        out["switch"] = 1.0 if st["switch"] else 0.0
    return out


def energy_counter_at(samples: pd.Series, t: pd.Timestamp) -> float:
    """Energy counter (kWh) at time t, interpolated between the readings around it (the counter only grows, so a
    straight line between two readings is a fair estimate); nan when there is no reading on both sides."""
    s = samples.dropna().sort_index()
    before, after = s[s.index <= t], s[s.index >= t]
    if before.empty or after.empty:
        return float("nan")
    t0, v0, t1, v1 = before.index[-1], before.iloc[-1], after.index[0], after.iloc[0]
    return v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0)


def daily_energy(samples: pd.Series, now_kwh: float | None = None, now: pd.Timestamp | None = None) -> pd.Series:
    """kWh per day (Asia/Bangkok) from the energy counter readings (+ an optional live reading for today).
    A counter reset (value drops) starts a new count instead of giving a negative day."""
    s = samples.dropna().sort_index()
    if now_kwh is not None and now_kwh == now_kwh:
        live = pd.Series([now_kwh], index=pd.DatetimeIndex([now or pd.Timestamp.now(tz=TZ)]))
        s = pd.concat([s, live]).sort_index() if len(s) else live
    if len(s) < 2:
        return pd.Series(dtype=float)
    s = s.where(s.diff().fillna(0) >= 0)                                  # reading after a reset: drop it
    s = s.dropna()
    days = pd.date_range(s.index[0].normalize(), s.index[-1].normalize() + pd.Timedelta("1D"), freq="D", tz=TZ)
    at = pd.Series([energy_counter_at(s, d) for d in days], index=days)
    at.iloc[-1] = at.iloc[-1] if at.iloc[-1] == at.iloc[-1] else s.iloc[-1]   # today: up to the last reading
    first = at.first_valid_index()
    if first is not None and first > days[0]:                             # first day: from the first reading
        at[days[0]] = s.iloc[0]
    out = at.diff().shift(-1).dropna()
    return out[out >= 0]



def phase_daily_energy(hist: pd.DataFrame, daily: pd.Series | None = None, max_gap_s: int = 1800) -> pd.DataFrame:
    """kWh per day and phase (columns a, b, c). The meter counts energy only in total, so each phase's power is
    integrated over the day (each reading held until the next, at most `max_gap_s`) and the counter's kWh of that day
    (`daily`, from daily_energy) is split in those proportions - the phases then add up to the counter exactly. A day
    without a counter value keeps the integrated kWh."""
    cols = [f"power_{p}" for p in "abc"]
    p = hist.reindex(columns=cols).dropna(how="all").sort_index()
    if p.empty:
        return pd.DataFrame(columns=list("abc"), dtype=float)
    dt = p.index.to_series().diff().shift(-1).dt.total_seconds().clip(upper=max_gap_s).fillna(0)
    e = p.fillna(0).mul(dt, axis=0) / 3.6e6
    per_day = e.groupby(e.index.normalize()).sum()
    per_day.columns = list("abc")
    per_day = per_day[per_day.sum(axis=1) > 0]
    if daily is None or daily.empty:
        return per_day
    share = per_day.div(per_day.sum(axis=1), axis=0)
    scaled = share.mul(daily.reindex(per_day.index), axis=0)
    return scaled.where(scaled.notna(), per_day)


# The two split-type indoor units on the Y=W wall (layout.py), named as in the room: left / right when facing them
# (from inside the room, looking towards +Y, the larger X is on the right). Each is the only big load on its phase.
AC_UNITS = {"a": dict(name="AC indoor unit 1", side="ขวา"), "c": dict(name="AC indoor unit 2", side="ซ้าย")}
AC_ON_W = 400          # phase power above this = the AC compressor runs (sockets / room light alone stay well below)


def ac_status(phase_w: dict) -> dict:
    """{'a': {'on': True, 'kw': 1.3, ...}, 'c': {...}} from per-phase power in W (nan -> on is None)."""
    out = {}
    for ph, u in AC_UNITS.items():
        w = phase_w.get(ph, float("nan"))
        out[ph] = dict(u, kw=w / 1000, on=None if w != w else bool(w > AC_ON_W))
    return out
