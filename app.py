import os
import threading
import time
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify

import check

app = Flask(__name__)
last_run = {"at": None, "exit_code": None}


def scheduler() -> None:
    interval = max(30, int(os.environ.get("CHECK_INTERVAL_SECONDS", "60")))
    while True:
        started = time.monotonic()
        try:
            code = check.main()
            last_run["at"] = datetime.now(timezone.utc).isoformat()
            last_run["exit_code"] = code
        except BaseException as exc:
            last_run["at"] = datetime.now(timezone.utc).isoformat()
            last_run["exit_code"] = 1
            print(f"Scheduler error: {exc}", flush=True)
        time.sleep(max(0, interval - (time.monotonic() - started)))


def keep_alive() -> None:
    url = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
    if not url:
        host = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
        if host:
            url = f"https://{host}"

    if not url:
        return

    interval = max(60, int(os.environ.get("KEEP_ALIVE_SECONDS", "300")))
    while True:
        time.sleep(interval)
        try:
            requests.get(f"{url}/health", timeout=15)
        except requests.RequestException as exc:
            print(f"Keep alive failed: {exc}", flush=True)


@app.get("/")
def home():
    return jsonify(status="ok", service="macbook-stock-alert")


@app.get("/health")
def health():
    return jsonify(status="ok", last_run=last_run)


if os.environ.get("RUN_SCHEDULER", "1") == "1":
    threading.Thread(target=scheduler, daemon=True).start()
    threading.Thread(target=keep_alive, daemon=True).start()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "10000")),
        threaded=True,
    )
