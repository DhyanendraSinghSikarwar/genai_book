---
name: refund-handling
description: Handle a refund request for a shop order. Use when a customer asks for a refund, a return or money back.
metadata:
  owner: support-team
  version: "1.0"
---

# Refund handling

1. Call `get_order` with the order id. If you do not have the id, call `list_orders`.
2. Read [the policy](references/policy.md) before you say whether it qualifies.
3. If it qualifies, call `request_refund`. A person confirms; never claim money moved before the tool says so.
4. If it does not qualify, quote the rule that applies and offer `create_ticket`.
