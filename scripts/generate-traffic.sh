#!/usr/bin/env bash
set -euo pipefail

ORDER_URL="http://localhost:8001"
PAYMENT_URL="http://localhost:8002"
USER_URL="http://localhost:8003"
DURATION="${1:-60}"  # seconds

echo "Generating traffic for ${DURATION}s..."
END=$((SECONDS + DURATION))

while [ $SECONDS -lt $END ]; do
  # Orders
  curl -sf -X POST "$ORDER_URL/orders" \
    -H "Content-Type: application/json" \
    -d '{"customer_id":"cust-001","items":[{"product":"laptop","qty":1,"price":999.99}]}' \
    > /dev/null &

  # Payments
  curl -sf -X POST "$PAYMENT_URL/payments" \
    -H "Content-Type: application/json" \
    -d '{"order_id":"ord-001","amount":999.99,"currency":"USD"}' \
    > /dev/null &

  # Users
  curl -sf -X POST "$USER_URL/auth/login" \
    -H "Content-Type: application/json" \
    -d '{"email":"test@example.com","password":"pass"}' \
    > /dev/null &

  sleep 0.1
done

wait
echo "✅ Traffic generation complete"
