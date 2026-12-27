"""Where Alertmanager posts. Stands in for Slack or PagerDuty. python -m ops.alert_receiver 5001"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        for a in body["alerts"]:
            print(a["status"].upper(), a["labels"]["alertname"], a["labels"].get("severity"),
                  a["labels"].get("release", ""), a["annotations"].get("summary", ""), flush=True)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(sys.argv[1]) if len(sys.argv) > 1 else 5001), Handler).serve_forever()
