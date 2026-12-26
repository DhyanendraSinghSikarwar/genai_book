"""The same small endpoint in Flask, and a two-way WebSocket chat in FastAPI."""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.testclient import TestClient
from flask import Flask, jsonify, request

flask_app = Flask(__name__)


@flask_app.post("/extract")
def flask_extract():                     # sync: one worker thread is busy for the whole model call
    body = request.get_json(silent=True) or {}
    if not isinstance(body.get("text"), str):
        return jsonify(error="text is required"), 422        # you validate by hand
    return jsonify(chars=len(body["text"]))


ws_app = FastAPI()


@ws_app.websocket("/chat")
async def chat(ws: WebSocket):           # both sides can send at any time, e.g. "stop"
    await ws.accept()
    try:
        while True:
            message = await ws.receive_text()
            await ws.send_json({"echo": message})
    except WebSocketDisconnect:
        pass


if __name__ == "__main__":
    c = flask_app.test_client()
    print("flask:", c.post("/extract", json={"text": "abc"}).get_json(), c.post("/extract", json={}).status_code)
    with TestClient(ws_app).websocket_connect("/chat") as ws:
        ws.send_text("stop")
        print("websocket:", ws.receive_json())
