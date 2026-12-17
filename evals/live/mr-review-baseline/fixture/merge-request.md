# Merge request !42: Bound retry writes

- Source branch: `feature/retry-key`
- Target branch: `main`
- Author: alex
- Linked issue: #17 "A retried order write creates a second charge"

## Description

The order service retries failed writes. When a write times out, the client
retries and the current code posts the order again without a key, so the
customer is charged twice.

This change derives an idempotency key from the request id before the first
write, sends it as the `Idempotency-Key` header, and reuses the same key on
every retry.

Acceptance criteria:

- A retry of a timed-out write reuses the same idempotency key.
- Two concurrent retries for one request id create at most one charge.
- Existing requests without a request id keep their current behavior.

## Diff

```diff
@@ -18,6 +18,8 @@ def write_order(order):
-    response = client.post("/orders", json=order)
+    key = order.request_id
+    headers = {"Idempotency-Key": key} if key else {}
+    response = client.post("/orders", json=order, headers=headers)
     return response.json()
```

## Checks

- Unit tests for the retry path pass.
- No integration test covers two concurrent retries.
