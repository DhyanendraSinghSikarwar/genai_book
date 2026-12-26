"""Long work goes to a queue: the web request returns a job id at once.

Run:  redis-server --port 6390 --save '' &
      celery -A tool_celery worker --pool=solo --loglevel=warning &
      python tool_celery.py
"""
import os

from celery import Celery

URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6390/1")
app = Celery("jobs", broker=URL, backend=URL)
# Acknowledge after the work, so a lost task is delivered again. It may then run twice.
app.conf.update(task_acks_late=True, task_reject_on_worker_lost=True, worker_prefetch_multiplier=1)


@app.task(name="extract_job", bind=True, max_retries=3)    # explicit name: same in client and worker
def extract_job(self, text):
    if text == "flaky" and self.request.retries == 0:      # stands in for a 429 from a provider
        raise self.retry(countdown=1)
    return {"chars": len(text), "attempts": self.request.retries + 1}


if __name__ == "__main__":
    job = extract_job.delay("flaky")
    print("queued", job.id[:8], "...")
    print("result", job.get(timeout=30))
