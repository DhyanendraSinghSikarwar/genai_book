"""A Streamlit front end for app.py.  Run:  streamlit run ui_streamlit.py"""
import os

import httpx
import streamlit as st

API = os.getenv("API_URL", "http://127.0.0.1:8000")
KEY = os.getenv("API_KEY", "dev-key")

st.title("Receipt reader")
text = st.text_area("Receipt text")                  # the script reruns on every interaction
if st.button("Extract") and text.strip():
    res = httpx.post(f"{API}/extract", json={"text": text},
                     headers={"x-api-key": KEY}, timeout=70)   # the key stays on the server
    if res.status_code == 200:
        st.json(res.json())
    else:
        st.error(f"error {res.status_code}")
