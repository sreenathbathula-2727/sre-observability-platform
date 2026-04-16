"""
Order Service — Flask microservice with Prometheus metrics
Simulates realistic traffic patterns: ~2% error rate, 50-300ms latency
"""

import os
import time
import random
import uuid
import logging
import json
from datetime import datetime

from flask import Flask, request, jsonify
from prometheus_client import (
    Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
)

# ── Structured logging ─────────────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def log_json(level: str, message: str, **kwargs):
    record = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "level": level.upper(),
        "service": SERVICE_NAME,
        "message": message,
        **kwargs,
    }
    print(json.dumps(record), flush=True)

# ── Configuration ──────────────────────────────────────────────────────────────
SERVICE_NAME = os.getenv("SERVICE_NAME", "order-service")
APP_ENV      = os.getenv("APP_ENV", "production")
ERROR_RATE   = float(os.getenv("ERROR_RATE", "0.02"))  # 2% error rate
PORT         = int(os.getenv("PORT", "8080"))

# ── Prometheus Metrics ─────────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status", "service"]
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint", "service"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)

ORDERS_CREATED = Counter(
    "orders_created_total",
    "Total orders created",
    ["status", "service"]
)

ACTIVE_ORDERS = Gauge(
    "active_orders_current",
    "Current number of active orders",
    ["service"]
)

QUEUE_DEPTH = Gauge(
    "order_queue_depth",
    "Current order processing queue depth",
    ["service"]
)

# ── Flask App ──────────────────────────────────────────────────────────────────
app = Flask(__name__)

# In-memory order store (for demo)
orders = {}


def record_request(method: str, endpoint: str, status: int, start_time: float):
    duration = time.time() - start_time
    REQUEST_COUNT.labels(
        method=method, endpoint=endpoint,
        status=str(status), service=SERVICE_NAME
    ).inc()
    REQUEST_LATENCY.labels(
        method=method, endpoint=endpoint, service=SERVICE_NAME
    ).observe(duration)


def simulate_processing():
    """Simulate realistic order processing time: 50-300ms, occasional spikes"""
    base_latency = random.uniform(0.05, 0.3)
    # 5% chance of slow request (simulate downstream dependency)
    if random.random() < 0.05:
        base_latency += random.uniform(0.5, 1.5)
    time.sleep(base_latency)


def should_error() -> bool:
    return random.random() < ERROR_RATE


# ── Health Endpoints ───────────────────────────────────────────────────────────
@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": SERVICE_NAME}), 200


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": SERVICE_NAME}), 200


# ── Metrics Endpoint ───────────────────────────────────────────────────────────
@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


# ── Order Endpoints ────────────────────────────────────────────────────────────
@app.route("/orders", methods=["POST"])
def create_order():
    start = time.time()
    trace_id = request.headers.get("X-Trace-ID", str(uuid.uuid4()))

    simulate_processing()

    if should_error():
        status = random.choice([500, 503, 502])
        record_request("POST", "/orders", status, start)
        ORDERS_CREATED.labels(status="error", service=SERVICE_NAME).inc()
        log_json("error", "Order creation failed", trace_id=trace_id, status=status)
        return jsonify({"error": "Internal server error", "trace_id": trace_id}), status

    order_id = str(uuid.uuid4())
    order = {
        "id": order_id,
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
        "items": request.json.get("items", []) if request.is_json else [],
        "customer_id": request.json.get("customer_id", "unknown") if request.is_json else "unknown",
        "total": round(random.uniform(10.0, 500.0), 2),
        "trace_id": trace_id,
    }
    orders[order_id] = order

    ORDERS_CREATED.labels(status="success", service=SERVICE_NAME).inc()
    ACTIVE_ORDERS.labels(service=SERVICE_NAME).inc()
    QUEUE_DEPTH.labels(service=SERVICE_NAME).set(len(orders))

    record_request("POST", "/orders", 201, start)
    log_json("info", "Order created", order_id=order_id, trace_id=trace_id,
             total=order["total"], duration_ms=round((time.time()-start)*1000, 2))

    return jsonify(order), 201


@app.route("/orders/<order_id>", methods=["GET"])
def get_order(order_id):
    start = time.time()

    if should_error():
        record_request("GET", "/orders/{id}", 500, start)
        return jsonify({"error": "Internal server error"}), 500

    if order_id not in orders:
        record_request("GET", "/orders/{id}", 404, start)
        return jsonify({"error": "Order not found", "id": order_id}), 404

    time.sleep(random.uniform(0.01, 0.05))
    order = orders[order_id]
    record_request("GET", "/orders/{id}", 200, start)
    return jsonify(order), 200


@app.route("/orders/<order_id>/status", methods=["PATCH"])
def update_order_status(order_id):
    start = time.time()
    if order_id not in orders:
        record_request("PATCH", "/orders/{id}/status", 404, start)
        return jsonify({"error": "Not found"}), 404

    new_status = request.json.get("status", "processing") if request.is_json else "processing"
    orders[order_id]["status"] = new_status

    if new_status == "completed":
        ACTIVE_ORDERS.labels(service=SERVICE_NAME).dec()

    record_request("PATCH", "/orders/{id}/status", 200, start)
    return jsonify({"id": order_id, "status": new_status}), 200


@app.route("/orders", methods=["GET"])
def list_orders():
    start = time.time()
    limit = int(request.args.get("limit", 20))
    order_list = list(orders.values())[-limit:]
    record_request("GET", "/orders", 200, start)
    return jsonify({"orders": order_list, "total": len(orders)}), 200


if __name__ == "__main__":
    log_json("info", f"Starting {SERVICE_NAME}", port=PORT, env=APP_ENV, error_rate=ERROR_RATE)
    # Seed some initial queue depth
    QUEUE_DEPTH.labels(service=SERVICE_NAME).set(0)
    ACTIVE_ORDERS.labels(service=SERVICE_NAME).set(0)
    app.run(host="0.0.0.0", port=PORT, threaded=True)
