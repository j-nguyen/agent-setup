SHOP-41: Publish an event when an order is created

Fulfilment and analytics need an `order.created` event for each order.

Acceptance criteria:
1. Every committed order produces an `order.created` event with `order_id`, `customer_id` and `total_cents`. Duplicates are fine.
2. An order that rolls back never produces an event.
3. A slow or unavailable broker never fails or delays order creation.
4. If publishing fails, the event is sent later.

Out of scope: replaying old events.
