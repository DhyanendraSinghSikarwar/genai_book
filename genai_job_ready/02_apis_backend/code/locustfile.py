"""Load test for app.py.  Run:  locust -f locustfile.py --headless -u 5 -r 5 -t 20s -H http://127.0.0.1:8000"""
from locust import HttpUser, constant, task


class Caller(HttpUser):
    wait_time = constant(0.2)

    @task
    def extract(self):
        self.client.post("/extract", json={"text": "Total 1.00 X"}, headers={"x-api-key": "dev-key"})
