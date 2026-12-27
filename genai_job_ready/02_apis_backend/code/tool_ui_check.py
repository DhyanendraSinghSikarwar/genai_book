"""Drives both UIs against a running app.py, without a browser.

Start first:  LLM_PROVIDERS=fake APP_KEYS=dev-key:dev uvicorn app:app
"""
from gradio_client import Client
from streamlit.testing.v1 import AppTest

from ui_gradio import demo

page = AppTest.from_file("ui_streamlit.py", default_timeout=60).run()
page.text_area[0].input("Total 1.00 X")
page.button[0].click().run()
print("streamlit:", page.json[0].value if page.json else page.error[0].value)

_, url, _ = demo.launch(prevent_thread_lock=True, quiet=True)
print("gradio:", Client(url, verbose=False).predict("Total 1.00 X", api_name="/extract"))
demo.close()
