"""Dashboards as code. python make_dashboard.py > dashboards/llmops.json"""
import json

PANELS = [
    ("Requests per second by outcome", "reqps", "sum by (outcome) (rate(app_requests_total[5m]))"),
    ("p95 latency by release", "s",
     "histogram_quantile(0.95, sum by (le, release) (rate(app_request_duration_seconds_bucket[5m])))"),
    ("Error share by release", "percentunit",
     'sum by (release) (rate(app_requests_total{outcome="error"}[5m])) / sum by (release) (rate(app_requests_total[5m]))'),
    ("Refused or uncited share", "percentunit",
     'sum by (release) (rate(app_requests_total{outcome=~"refused|uncited"}[5m])) / sum by (release) (rate(app_requests_total[5m]))'),
    ("Tokens per second", "none",
     'label_replace(sum(rate(gen_ai_client_inference_usage_input_tokens_total[5m])), "kind", "input", "", "") or '
     'label_replace(sum(rate(gen_ai_client_inference_usage_output_tokens_total[5m])), "kind", "output", "", "")'),
    ("Spend, USD per day at current rate", "currencyUSD",
     "sum by (release) (rate(app_cost_usd_total[5m])) * 86400"),
]
panels = [{"id": i + 1, "title": title, "type": "timeseries",
           "datasource": {"type": "prometheus", "uid": "prom"},
           "gridPos": {"h": 8, "w": 12, "x": 12 * (i % 2), "y": 8 * (i // 2)},
           "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
           "targets": [{"expr": expr, "refId": "A"}]}
          for i, (title, unit, expr) in enumerate(PANELS)]
print(json.dumps({"uid": "llmops", "title": "Policy assistant", "schemaVersion": 39,
                  "refresh": "10s", "time": {"from": "now-30m", "to": "now"}, "panels": panels}, indent=1))
