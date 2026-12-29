"""Demo HTTP service with Prometheus metrics and switchable failures (stdlib only).

GET  /              simulated work; may fail or be slow
GET  /metrics       Prometheus metrics
GET  /chaos         show settings; POST /chaos?error_rate=0.5&slow_rate=0.2 changes them
POST /alerts        Alertmanager webhook; prints alerts to the container log
"""

import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

BUCKETS = (0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5)
METRIC = "http_request_duration_seconds"

lock = threading.Lock()
chaos = {"error_rate": 0.001, "slow_rate": 0.002}
# Both codes exist from the start, so the error query returns 0 instead of no data.
hist = {c: {"buckets": [0] * len(BUCKETS), "sum": 0.0, "count": 0} for c in ("200", "500")}


def observe(code, seconds):
    with lock:
        h = hist[code]
        h["sum"] += seconds
        h["count"] += 1
        for i, le in enumerate(BUCKETS):
            if seconds <= le:
                h["buckets"][i] += 1


def render_metrics():
    lines = [f"# HELP {METRIC} Request duration.", f"# TYPE {METRIC} histogram"]
    with lock:
        for code, h in hist.items():
            for le, n in zip(BUCKETS, h["buckets"]):
                lines.append(f'{METRIC}_bucket{{code="{code}",le="{le}"}} {n}')
            lines.append(f'{METRIC}_bucket{{code="{code}",le="+Inf"}} {h["count"]}')
            lines.append(f'{METRIC}_sum{{code="{code}"}} {h["sum"]}')
            lines.append(f'{METRIC}_count{{code="{code}"}} {h["count"]}')
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, content_type="application/json"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.work()
        elif path == "/metrics":
            self.reply(200, render_metrics(), "text/plain; version=0.0.4")
        elif path == "/healthz":
            self.reply(200, '{"status":"ok"}\n')
        elif path == "/chaos":
            self.reply(200, json.dumps(chaos) + "\n")
        else:
            self.reply(404, '{"error":"not found"}\n')

    def do_POST(self):
        url = urlsplit(self.path)
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if url.path == "/chaos":
            self.set_chaos(dict(parse_qsl(url.query)))
        elif url.path == "/alerts":
            for a in json.loads(body).get("alerts", []):
                labels = a.get("labels", {})
                print(
                    f"ALERT {a.get('status')} {labels.get('alertname')} "
                    f"severity={labels.get('sloth_severity')} slo={labels.get('sloth_slo')}"
                )
            self.reply(200, "{}\n")
        else:
            self.reply(404, '{"error":"not found"}\n')

    def work(self):
        started = time.perf_counter()
        slow = random.random() < chaos["slow_rate"]
        time.sleep(random.uniform(0.5, 0.8) if slow else random.uniform(0.01, 0.12))
        failed = random.random() < chaos["error_rate"]
        code = 500 if failed else 200
        observe(str(code), time.perf_counter() - started)
        self.reply(code, json.dumps({"ok": not failed}) + "\n")

    def set_chaos(self, params):
        try:
            new = {k: float(v) for k, v in params.items()}
        except ValueError:
            new = None
        if not new or any(k not in chaos or not 0 <= v <= 1 for k, v in new.items()):
            self.reply(400, '{"error":"use error_rate and/or slow_rate, between 0 and 1"}\n')
            return
        chaos.update(new)
        print(f"CHAOS {chaos}")
        self.reply(200, json.dumps(chaos) + "\n")

    def log_message(self, *args):
        pass  # keep the log readable: only CHAOS and ALERT lines


if __name__ == "__main__":
    ThreadingHTTPServer(("", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
