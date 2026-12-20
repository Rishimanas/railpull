import json
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLL_SCRIPT = ROOT / "ntes" / "poll_delays.py"
DELAYS_FILE = ROOT / "data" / "out" / "delays.json"
API_URL = "https://the-railman.onrender.com/api/radar/delays/bulk"

STATIONS = 250
HOURS = 8
MIN_PUSH_DELAY = -120      # Include before/early runs up to -2h
MAX_PUSH_DELAY = 480       # 8h cap to avoid stale board entries misplacing trains


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def run_sweep():
    log(f"Starting NTES sweep ({STATIONS} stations, +/-{HOURS}h)...")
    res = subprocess.run(
        [sys.executable, str(POLL_SCRIPT), "--stations", str(STATIONS), "--hours", str(HOURS)],
        cwd=str(ROOT),
    )
    if res.returncode != 0:
        log(f"Sweep exited with code {res.returncode}")
        return False
    return True


def push_delays():
    if not DELAYS_FILE.exists():
        log("delays.json not found.")
        return
    raw = json.loads(DELAYS_FILE.read_text(encoding="utf-8"))
    trains = raw.get("trains", {})
    payload = {}
    skipped = 0
    for tn, info in trains.items():
        if isinstance(info, dict) and "d" in info:
            d = int(info["d"])
            if MIN_PUSH_DELAY <= d <= MAX_PUSH_DELAY:
                payload[str(tn).strip()] = d
            else:
                skipped += 1
    if not payload:
        log("No valid delay entries to push.")
        return
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            log(f"Pushed {len(payload)} delays (skipped {skipped} out of range) -> {body}")
    except Exception as e:
        log(f"Push failed: {e}")


if __name__ == "__main__":
    if run_sweep():
        push_delays()
