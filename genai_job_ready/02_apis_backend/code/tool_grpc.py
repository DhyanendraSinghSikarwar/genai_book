"""gRPC: a typed contract (extract.proto), unary and streaming calls, deadlines. Runs locally."""
import sys
from concurrent import futures
from pathlib import Path

import grpc

sys.path.insert(0, str(Path(__file__).parent))
protos, services = grpc.protos_and_services("extract.proto")     # needs grpcio-tools


class Extractor(services.ExtractorServicer):
    def Extract(self, request, context):
        return protos.ExtractReply(json='{"chars": %d}' % len(request.text))

    def ExtractStream(self, request, context):
        for word in request.text.split():
            yield protos.Token(text=word)


if __name__ == "__main__":
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    services.add_ExtractorServicer_to_server(Extractor(), server)
    port = server.add_insecure_port("127.0.0.1:0")          # plaintext: local demo only
    server.start()
    with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
        stub = services.ExtractorStub(channel)
        ask = protos.ExtractRequest(text="TOTAL 12.50")
        print("unary:", stub.Extract(ask, timeout=5).json)      # timeout = deadline
        print("stream:", [t.text for t in stub.ExtractStream(ask, timeout=5)])
    server.stop(0)
