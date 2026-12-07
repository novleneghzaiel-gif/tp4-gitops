import os
import time
from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

VERSION = os.getenv("APP_VERSION", "v1")
app = FastAPI(title="tp4-app")

REQS = Counter("app_http_requests_total", "Total HTTP requests", ["path", "status"])
LAT = Histogram("app_http_request_duration_seconds", "Request latency", ["path"])


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)
    start = time.time()
    response = await call_next(request)
    LAT.labels(request.url.path).observe(time.time() - start)
    REQS.labels(request.url.path, str(response.status_code)).inc()
    return response


@app.get("/")
def root():
    return {"app": "tp4-app", "version": VERSION}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/work")
def work():
    s = 0
    for i in range(300_000):
        s += i * i
    return {"result": s}


@app.get("/error")
def error():
    return Response(content="boom", status_code=500)


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
