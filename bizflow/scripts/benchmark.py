"""Нагрузочный замер времени отклика API: среднее, медиана, 95-й перцентиль.

Запуск (сервер должен работать, БД — с демо-данными):
    python -m scripts.benchmark --url http://127.0.0.1:5000 --requests 200 --workers 8
"""
import argparse
import json
import statistics
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ENDPOINTS = [
    "/api/orders?page=1&page_size=10",
    "/api/orders?q=принтер&status=done",
    "/api/orders?sort=-total&page=3",
    "/api/clients?q=ООО",
    "/api/orders/7",
    "/api/stats/dashboard",
    "/api/services",
]


def call(url, token=None, data=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=headers)
    t0 = time.perf_counter()
    with urllib.request.urlopen(req) as resp:
        body = resp.read()
        status = resp.status
    return (time.perf_counter() - t0) * 1000, status, body


def percentile(values, p):
    values = sorted(values)
    k = (len(values) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(values) - 1)
    return values[f] + (values[c] - values[f]) * (k - f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:5000")
    ap.add_argument("--requests", type=int, default=200, help="запросов на каждый эндпоинт")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    _, _, body = call(args.url + "/api/auth/login", data={"email": "admin@bizflow.local", "password": "Admin123"})
    token = json.loads(body)["token"]

    rows, all_times, errors = [], [], 0
    with ThreadPoolExecutor(args.workers) as pool:
        for ep in ENDPOINTS:
            results = list(pool.map(lambda _: call(args.url + urllib.parse.quote(ep, safe="/?=&-"), token),
                                    range(args.requests)))
            times = [r[0] for r in results]
            errors += sum(1 for r in results if r[1] >= 400)
            all_times += times
            rows.append((ep, statistics.mean(times), statistics.median(times), percentile(times, 95)))

    print(f"{'Эндпоинт':42} {'Сред., мс':>10} {'Медиана':>9} {'P95, мс':>9}")
    for ep, avg, med, p95 in rows:
        print(f"{ep:42} {avg:10.1f} {med:9.1f} {p95:9.1f}")
    print(f"{'ВСЕ ЗАПРОСЫ (' + str(len(all_times)) + ')':42} {statistics.mean(all_times):10.1f} "
          f"{statistics.median(all_times):9.1f} {percentile(all_times, 95):9.1f}")
    print(f"Ошибок: {errors}")


if __name__ == "__main__":

    main()
