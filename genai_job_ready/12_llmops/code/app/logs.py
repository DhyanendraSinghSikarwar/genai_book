"""One JSON object per line, with the trace id, and PII masked before it is written."""
import json
import logging
import sys
import time

from opentelemetry import trace

from .pii import redact

# Generated ids are never masked: a run of digits inside one can look like an ID number.
IDS = {"request_id", "trace_id", "span_id"}


def scrub(value):
    """Mask each string before JSON encoding. Masking the finished line can break the JSON."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, dict):
        return {k: v if k in IDS else scrub(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrub(v) for v in value]
    return redact(str(value))


class JsonFormatter(logging.Formatter):
    def format(self, record):
        ctx = trace.get_current_span().get_span_context()
        out = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
               "level": record.levelname, "event": record.getMessage()}
        if ctx.is_valid:
            out["trace_id"] = f"{ctx.trace_id:032x}"
            out["span_id"] = f"{ctx.span_id:016x}"
        out.update(getattr(record, "fields", {}))
        if record.exc_info:
            out["exception"] = self.formatException(record.exc_info)
        return json.dumps(scrub(out), ensure_ascii=False)


def get_logger(name="app"):
    log = logging.getLogger(name)
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False
    return log
