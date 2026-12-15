import os
import socket
import time

from flask import Flask, jsonify, request

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("app")

app = Flask(__name__)

APP_VERSION = os.environ.get("APP_VERSION", "1.0")
MAX_SECONDS = 15
DEFAULT_SECONDS = 5


def is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


@app.route("/api/message")
def message():
    return jsonify(message="Hello from Python v2!", application="Kubernetes homework")


@app.route("/api/info")
def info():
    return jsonify(hostname=socket.gethostname(), version=APP_VERSION)


@app.route("/api/compute")
def compute():
    try:
        seconds = float(request.args.get("seconds", DEFAULT_SECONDS))
    except ValueError:
        return jsonify(error="seconds must be a number"), 400
    seconds = max(0.0, min(seconds, MAX_SECONDS))

    start = time.time()
    n, primes_found = 2, 0
    while time.time() - start < seconds:
        if is_prime(n):
            primes_found += 1
        n += 1

    return jsonify(
        hostname=socket.gethostname(),
        execution_time=round(time.time() - start, 2),
        calculation="prime numbers",
        result=primes_found,
    )


@app.route("/health")
def health():
    return jsonify(status="ok"), 200


def run_server():
    app.run(host="0.0.0.0", port=5000, threaded=True)


def env_required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Hiányzó környezeti változó: {name}")
    return value


def send_compute_request(backend_url, duration, timeout):
    start = time.time()
    try:
        resp = requests.get(
            f"{backend_url}/api/compute",
            params={"seconds": duration},
            timeout=timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        return (f"OK   host={data['hostname']} "
                f"exec={data['execution_time']}s total={time.time() - start:.1f}s")
    except (requests.RequestException, ValueError, KeyError) as e:
        return f"HIBA {type(e).__name__}: {e}"


def run_load_generator():
    backend_url = env_required("BACKEND_URL").rstrip("/")
    interval = float(env_required("REQUEST_INTERVAL"))
    duration = float(env_required("COMPUTE_DURATION"))
    concurrency = int(env_required("CONCURRENT_REQUESTS"))
    timeout = duration + 30

    log.info("Load generator indul: url=%s interval=%ss duration=%ss concurrency=%s",
             backend_url, interval, duration, concurrency)

    batch = 0
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        while True:
            batch += 1
            futures = [executor.submit(send_compute_request, backend_url, duration, timeout)
                       for _ in range(concurrency)]
            for f in as_completed(futures):
                log.info("[batch %d] %s", batch, f.result())
            time.sleep(interval)


if __name__ == "__main__":
    mode = os.environ.get("APP_MODE", "server")
    if mode == "server":
        run_server()
    elif mode == "load-generator":
        run_load_generator()
    else:
        raise SystemExit(f"Ismeretlen APP_MODE: {mode}")