"""Print one request's trace as a tree, using an in-memory exporter. No backend needed."""
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import pipeline, telemetry


def show(spans):
    kids = {}
    for s in spans:
        kids.setdefault(s.parent.span_id if s.parent else None, []).append(s)

    def walk(parent, depth):
        for s in sorted(kids.get(parent, []), key=lambda s: s.start_time):
            attrs = {k: v for k, v in s.attributes.items() if k != "gen_ai.retrieval.documents"}
            print(f"{'  ' * depth}{s.name}  [{(s.end_time - s.start_time) / 1e6:.1f} ms]")
            for k, v in sorted(attrs.items()):
                print(f"{'  ' * depth}    {k} = {v}")
            walk(s.context.span_id, depth + 1)
    walk(None, 0)


if __name__ == "__main__":
    memory = InMemorySpanExporter()
    telemetry.tracer_provider = telemetry.setup_tracing(exporter=memory)
    out = pipeline.run("How often are passwords rotated? I am ravi@example.com", "ravi", "hr", "r1")
    telemetry.tracer_provider.force_flush()
    print(out["answer"], "\n")
    show(memory.get_finished_spans())
