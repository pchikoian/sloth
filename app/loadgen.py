"""Constant load: WORKERS threads, each sending about 2 requests/second."""

import os
import threading
import time
import urllib.error
import urllib.request

TARGET = os.environ.get("TARGET", "http://localhost:8080")
WORKERS = int(os.environ.get("WORKERS", "10"))


def worker():
    while True:
        started = time.monotonic()
        try:
            urllib.request.urlopen(TARGET + "/", timeout=5).read()
        except urllib.error.HTTPError as e:
            e.close()  # injected 500s are expected
        except OSError as e:
            print(f"request failed: {e}")
        time.sleep(max(0, 0.5 - (time.monotonic() - started)))


threads = [threading.Thread(target=worker) for _ in range(WORKERS)]
for t in threads:
    t.start()
    time.sleep(0.5 / WORKERS)
