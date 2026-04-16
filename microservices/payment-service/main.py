"""
Payment Service — Flask microservice with Prometheus metrics
Simulates: 1% error rate, 100-800ms latency (payment processing is slow)
"""

import os
import time
import random
import uuid
import json
from datetime import datetime

from flask import Flask, request, jsonify
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

SERVICE_NAME = os.getenv("SERVICE_NAME", "payment-service")
ERROR_RATE   = float(os.getenv("ERROR_RATE", "0.01"))
PORT         = int(os.getenv("PORT", "8080"))

# ── Prometheus Metrics ─────────────────────────────────────────────────────────
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status", "service"]
)

REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint", "service"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0]
)

PAYMENTS_PROCESSED = Counter(
    "payments_processed_total",
    "Total payments processed",
    ["status", "payment_method", "service"]
)

PAYMENT_AMOUNT = Histogram(
    "payment_amount_dollars",
    "Payment amounts in dollars",
    ["service"],
    buckets=[10, 50, 100, 250, 500, 1000, 5000]
)

ACTIVE_TRANSACTIONS = Gauge(
    "payment_active_transactions",
    "Currently processing transactions",
    ["service"]
)

app = Flask(__name__)
payments = {}

PAYMENT_METHODS = ["credit_card", "debit_card", "bank_transfer", "digital_wallet"]


def record_request(method, endpoint, status, start):
    duration = time.time() - start
    REQUEST_COUNT.labels(method=method, endpoint=endpoint,
                         status=str(status), service=SERVICE_NAME).inc()
    REQUEST_LATENCY.labels(method=method, endpoint=endpoint,
                           service=SERVICE_NAME).observe(duration)


def simulate_payment_processing():
    """Payment processing: slower than order service (bank calls)"""
    latency = random.uniform(0.1, 0.8)
    # 3% chance of very slow payment (cross-border, fraud check)
    if random.random() < 0.03:
        latency += random.uniform(1.0, 3.0)
    time.sleep(latency)


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": SERVICE_NAME}), 200


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": SERVICE_NAME}), 200


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/payments", methods=["POST"])
def process_payment():
    start = time.time()
    payment_id = str(uuid.uuid4())
    trace_id = request.headers.get("X-Trace-ID", str(uuid.uuid4()))
    payment_method = random.choice(PAYMENT_METHODS)
    amount = round(random.uniform(5.0, 2000.0), 2)

    ACTIVE_TRANSACTIONS.labels(service=SERVICE_NAME).inc()
    simulate_payment_processing()
    ACTIVE_TRANSACTIONS.labels(service=SERVICE_NAME).dec()

    if random.random() < ERROR_RATE:
        status = random.choice([500, 402, 422])
        PAYMENTS_PROCESSED.labels(status="failed", payment_method=payment_method,
                                   service=SERVICE_NAME).inc()
        record_request("POST", "/payments", status, start)
        print(json.dumps({"level": "ERROR", "service": SERVICE_NAME,
                          "message": "Payment failed", "payment_id": payment_id,
                          "trace_id": trace_id, "error_code": status}), flush=True)
        return jsonify({"error": "Payment failed", "trace_id": trace_id}), status

    payment = {
        "id": payment_id,
        "status": "completed",
        "amount": amount,
        "currency": "USD",
        "payment_method": payment_method,
        "order_id": (request.json or {}).get("order_id", str(uuid.uuid4())),
        "processed_at": datetime.utcnow().isoformat(),
        "trace_id": trace_id,
    }
    payments[payment_id] = payment
    PAYMENTS_PROCESSED.labels(status="success", payment_method=payment_method,
                               service=SERVICE_NAME).inc()
    PAYMENT_AMOUNT.labels(service=SERVICE_NAME).observe(amount)

    record_request("POST", "/payments", 201, start)
    print(json.dumps({"level": "INFO", "service": SERVICE_NAME,
                      "message": "Payment processed", "payment_id": payment_id,
                      "amount": amount, "method": payment_method}), flush=True)
    return jsonify(payment), 201


@app.route("/payments/<payment_id>", methods=["GET"])
def get_payment(payment_id):
    start = time.time()
    if payment_id not in payments:
        record_request("GET", "/payments/{id}", 404, start)
        return jsonify({"error": "Payment not found"}), 404
    time.sleep(random.uniform(0.01, 0.05))
    record_request("GET", "/payments/{id}", 200, start)
    return jsonify(payments[payment_id]), 200


@app.route("/payments/refund/<payment_id>", methods=["POST"])
def refund_payment(payment_id):
    start = time.time()
    if payment_id not in payments:
        record_request("POST", "/payments/refund/{id}", 404, start)
        return jsonify({"error": "Payment not found"}), 404
    simulate_payment_processing()
    refund = {
        "refund_id": str(uuid.uuid4()),
        "payment_id": payment_id,
        "amount": payments[payment_id]["amount"],
        "status": "refunded",
        "refunded_at": datetime.utcnow().isoformat(),
    }
    PAYMENTS_PROCESSED.labels(status="refunded", payment_method="refund",
                               service=SERVICE_NAME).inc()
    record_request("POST", "/payments/refund/{id}", 200, start)
    return jsonify(refund), 200


if __name__ == "__main__":
    ACTIVE_TRANSACTIONS.labels(service=SERVICE_NAME).set(0)
    app.run(host="0.0.0.0", port=PORT, threaded=True)
