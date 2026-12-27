"""The same front end in Gradio.  Run:  python ui_gradio.py"""
import os

import gradio as gr
import httpx

API = os.getenv("API_URL", "http://127.0.0.1:8000")
KEY = os.getenv("API_KEY", "dev-key")


def extract(text):
    res = httpx.post(f"{API}/extract", json={"text": text},
                     headers={"x-api-key": KEY}, timeout=70)
    return res.json() if res.status_code == 200 else {"error": res.status_code}


demo = gr.Interface(fn=extract, inputs=gr.Textbox(lines=6, label="Receipt text"),
                    outputs=gr.JSON(), title="Receipt reader")

if __name__ == "__main__":
    demo.launch()                                    # http://127.0.0.1:7860
