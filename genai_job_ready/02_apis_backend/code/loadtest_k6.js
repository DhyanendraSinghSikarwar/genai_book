// k6 run loadtest_k6.js   (same test as locustfile.py)
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  duration: "20s",
  thresholds: { http_req_duration: ["p(95)<2000"] },   // fail the run if p95 is slower
};

export default function () {
  const res = http.post("http://127.0.0.1:8000/extract", JSON.stringify({ text: "Total 1.00 X" }),
    { headers: { "Content-Type": "application/json", "x-api-key": "dev-key" } });
  check(res, { "status is 200": (r) => r.status === 200 });
  sleep(0.2);
}
