"""
User Service — Flask microservice with Prometheus metrics
Auth endpoints, user management, low error rate (0.5%)
"""

import os
import time
import random
import uuid
import json
from datetime import datetime

from flask import Flask, request, jsonify
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

SERVICE_NAME = os.getenv("SERVICE_NAME", "user-service")
ERROR_RATE   = float(os.getenv("ERROR_RATE", "0.005"))
PORT         = int(os.getenv("PORT", "8080"))

REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests",
    ["method", "endpoint", "status", "service"]
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency",
    ["method", "endpoint", "service"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0]
)
AUTH_EVENTS = Counter(
    "auth_events_total", "Authentication events",
    ["event_type", "service"]
)
ACTIVE_SESSIONS = Gauge(
    "user_active_sessions", "Current active user sessions",
    ["service"]
)

app = Flask(__name__)
users = {}
sessions = {}

ROLES = ["customer", "premium_customer", "admin", "analyst"]


def record_request(method, endpoint, status, start):
    duration = time.time() - start
    REQUEST_COUNT.labels(method=method, endpoint=endpoint,
                         status=str(status), service=SERVICE_NAME).inc()
    REQUEST_LATENCY.labels(method=method, endpoint=endpoint,
                           service=SERVICE_NAME).observe(duration)


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": SERVICE_NAME}), 200


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": SERVICE_NAME}), 200


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/users", methods=["POST"])
def create_user():
    start = time.time()
    time.sleep(random.uniform(0.01, 0.08))

    if random.random() < ERROR_RATE:
        record_request("POST", "/users", 500, start)
        return jsonify({"error": "Internal error"}), 500

    user_id = str(uuid.uuid4())
    data = request.json or {}
    user = {
        "id": user_id,
        "email": data.get("email", f"user-{user_id[:8]}@example.com"),
        "role": data.get("role", random.choice(ROLES)),
        "created_at": datetime.utcnow().isoformat(),
        "status": "active",
    }
    users[user_id] = user
    record_request("POST", "/users", 201, start)
    return jsonify(user), 201


@app.route("/users/<user_id>", methods=["GET"])
def get_user(user_id):
    start = time.time()
    time.sleep(random.uniform(0.005, 0.03))
    if user_id not in users:
        record_request("GET", "/users/{id}", 404, start)
        return jsonify({"error": "User not found"}), 404
    record_request("GET", "/users/{id}", 200, start)
    return jsonify(users[user_id]), 200


@app.route("/auth/login", methods=["POST"])
def login():
    start = time.time()
    time.sleep(random.uniform(0.02, 0.1))

    if random.random() < ERROR_RATE:
        AUTH_EVENTS.labels(event_type="login_failed", service=SERVICE_NAME).inc()
        record_request("POST", "/auth/login", 401, start)
        return jsonify({"error": "Invalid credentials"}), 401

    session_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    sessions[session_id] = {
        "session_id": session_id,
        "user_id": user_id,
        "created_at": datetime.utcnow().isoformat(),
        "expires_at": datetime.utcnow().isoformat(),
    }
    ACTIVE_SESSIONS.labels(service=SERVICE_NAME).set(len(sessions))
    AUTH_EVENTS.labels(event_type="login_success", service=SERVICE_NAME).inc()
    record_request("POST", "/auth/login", 200, start)
    return jsonify({"token": session_id, "user_id": user_id}), 200


@app.route("/auth/logout", methods=["POST"])
def logout():
    start = time.time()
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    if token in sessions:
        del sessions[token]
        ACTIVE_SESSIONS.labels(service=SERVICE_NAME).set(len(sessions))
        AUTH_EVENTS.labels(event_type="logout", service=SERVICE_NAME).inc()
    record_request("POST", "/auth/logout", 200, start)
    return jsonify({"status": "logged out"}), 200


@app.route("/users/<user_id>/profile", methods=["GET"])
def get_profile(user_id):
    start = time.time()
    time.sleep(random.uniform(0.01, 0.05))
    if user_id not in users:
        record_request("GET", "/users/{id}/profile", 404, start)
        return jsonify({"error": "Not found"}), 404
    profile = {**users[user_id], "preferences": {"theme": "dark", "notifications": True}}
    record_request("GET", "/users/{id}/profile", 200, start)
    return jsonify(profile), 200


if __name__ == "__main__":
    ACTIVE_SESSIONS.labels(service=SERVICE_NAME).set(0)
    app.run(host="0.0.0.0", port=PORT, threaded=True)
