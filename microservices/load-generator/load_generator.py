"""
Load Generator — continuous realistic traffic against all 3 services
Configurable RPS, burst simulation, random endpoint selection
"""

import os
import time
import uuid
import random
import threading
import json
import logging
from datetime import datetime

import requests

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Configuration ──────────────────────────────────────────────────────────────
ORDER_SERVICE_URL   = os.getenv("ORDER_SERVICE_URL", "http://order-service:8080")
PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:8080")
USER_SERVICE_URL    = os.getenv("USER_SERVICE_URL", "http://user-service:8080")
REQUESTS_PER_SECOND = float(os.getenv("REQUESTS_PER_SECOND", "10"))
BURST_ENABLED       = os.getenv("BURST_ENABLED", "true").lower() == "true"

# ── Stats tracking ─────────────────────────────────────────────────────────────
stats = {
    "total_requests": 0,
    "errors": 0,
    "start_time": time.time(),
}
stats_lock = threading.Lock()

session = requests.Session()
session.timeout = 5


def make_request(method: str, url: str, **kwargs) -> int:
    """Make HTTP request, return status code"""
    try:
        resp = session.request(method, url, **kwargs)
        with stats_lock:
            stats["total_requests"] += 1
            if resp.status_code >= 500:
                stats["errors"] += 1
        return resp.status_code
    except requests.RequestException as e:
        with stats_lock:
            stats["total_requests"] += 1
            stats["errors"] += 1
        return 0


# ── Order Service Traffic ──────────────────────────────────────────────────────
def generate_order_traffic():
    products = ["laptop", "phone", "headphones", "keyboard", "monitor", "tablet"]
    customers = [str(uuid.uuid4()) for _ in range(100)]

    r = random.random()
    if r < 0.60:
        # Create order (most common)
        payload = {
            "customer_id": random.choice(customers),
            "items": [
                {"product": random.choice(products), "qty": random.randint(1, 3),
                 "price": round(random.uniform(9.99, 999.99), 2)}
            ],
        }
        make_request("POST", f"{ORDER_SERVICE_URL}/orders",
                     json=payload, headers={"X-Trace-ID": str(uuid.uuid4())})
    elif r < 0.90:
        # Get order (cache hits)
        make_request("GET", f"{ORDER_SERVICE_URL}/orders?limit=10")
    else:
        # Get specific order
        make_request("GET", f"{ORDER_SERVICE_URL}/orders/{uuid.uuid4()}")


# ── Payment Service Traffic ────────────────────────────────────────────────────
def generate_payment_traffic():
    r = random.random()
    if r < 0.70:
        # Process payment
        payload = {
            "order_id": str(uuid.uuid4()),
            "amount": round(random.uniform(5.0, 500.0), 2),
            "currency": "USD",
        }
        make_request("POST", f"{PAYMENT_SERVICE_URL}/payments",
                     json=payload, headers={"X-Trace-ID": str(uuid.uuid4())})
    else:
        # Get payment status
        make_request("GET", f"{PAYMENT_SERVICE_URL}/payments/{uuid.uuid4()}")


# ── User Service Traffic ───────────────────────────────────────────────────────
def generate_user_traffic():
    r = random.random()
    if r < 0.40:
        # Login (very common)
        make_request("POST", f"{USER_SERVICE_URL}/auth/login",
                     json={"email": f"user{random.randint(1,1000)}@example.com",
                           "password": "password"})
    elif r < 0.70:
        # Get user profile
        make_request("GET", f"{USER_SERVICE_URL}/users/{uuid.uuid4()}/profile")
    elif r < 0.85:
        # Create user
        make_request("POST", f"{USER_SERVICE_URL}/users",
                     json={"email": f"newuser{uuid.uuid4().hex[:8]}@example.com"})
    else:
        # Logout
        make_request("POST", f"{USER_SERVICE_URL}/auth/logout",
                     headers={"Authorization": f"Bearer {uuid.uuid4()}"})


# ── Traffic generators list ────────────────────────────────────────────────────
# Weighted: orders 50%, payments 30%, users 20%
GENERATORS = (
    [generate_order_traffic] * 5 +
    [generate_payment_traffic] * 3 +
    [generate_user_traffic] * 2
)


def wait_for_services():
    """Poll until all services are up"""
    services = [
        (ORDER_SERVICE_URL, "order-service"),
        (PAYMENT_SERVICE_URL, "payment-service"),
        (USER_SERVICE_URL, "user-service"),
    ]
    for url, name in services:
        while True:
            try:
                resp = requests.get(f"{url}/health", timeout=2)
                if resp.status_code == 200:
                    logger.info(f"✅ {name} is ready")
                    break
            except Exception:
                logger.info(f"⏳ Waiting for {name}...")
                time.sleep(2)


def print_stats():
    """Print request stats every 30 seconds"""
    while True:
        time.sleep(30)
        elapsed = time.time() - stats["start_time"]
        with stats_lock:
            total = stats["total_requests"]
            errors = stats["errors"]
        rps = total / elapsed if elapsed > 0 else 0
        error_rate = (errors / total * 100) if total > 0 else 0
        logger.info(
            json.dumps({
                "timestamp": datetime.utcnow().isoformat(),
                "total_requests": total,
                "errors": errors,
                "rps": round(rps, 2),
                "error_rate_pct": round(error_rate, 3),
                "elapsed_seconds": round(elapsed, 0),
            })
        )


def burst_traffic():
    """Simulate traffic bursts every 5 minutes"""
    while BURST_ENABLED:
        time.sleep(300)  # Every 5 minutes
        logger.info("🚀 Starting traffic burst (2x RPS for 30s)...")
        burst_end = time.time() + 30
        while time.time() < burst_end:
            random.choice(GENERATORS)()
            time.sleep(0.5 / REQUESTS_PER_SECOND)
        logger.info("✅ Traffic burst complete")


def main():
    logger.info(f"Starting load generator: {REQUESTS_PER_SECOND} RPS")
    wait_for_services()

    # Start stats reporter thread
    threading.Thread(target=print_stats, daemon=True).start()

    # Start burst thread
    if BURST_ENABLED:
        threading.Thread(target=burst_traffic, daemon=True).start()

    # Main traffic loop
    interval = 1.0 / REQUESTS_PER_SECOND
    while True:
        generator = random.choice(GENERATORS)
        t = threading.Thread(target=generator, daemon=True)
        t.start()
        time.sleep(interval)


if __name__ == "__main__":
    main()
