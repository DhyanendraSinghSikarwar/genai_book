"""Semantic turn detection: is the speaker finished, or only pausing?

Run in the voice-framework environment (requirements-voice.txt):
    python -B ex10_semantic_turn.py
Uses the Smart Turn v3.2 CPU model that ships inside Pipecat (BSD 2-Clause).
"""
import time
import wave

import numpy as np
from pipecat.audio.turn.smart_turn.local_smart_turn_v3 import LocalSmartTurnAnalyzerV3

from common import SAMPLES, THREADS


def read(path):
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768


model = LocalSmartTurnAnalyzerV3(cpu_count=THREADS)
print(f"{'clip':10} {'truth':11} {'probability finished':>21} {'decision':>10} {'ms':>6}")
right = 0
for i in range(4):
    for kind, finished in (("cut", False), ("full", True)):
        audio = read(SAMPLES / f"turn{i}_{kind}.wav")
        start = time.perf_counter()
        result = model._predict_endpoint(audio)       # private method: offline demo only
        ms = (time.perf_counter() - start) * 1000
        right += bool(result["prediction"]) == finished
        print(f"turn{i}_{kind:5} {'finished' if finished else 'unfinished':11} {result['probability']:21.2f} "
              f"{'reply' if result['prediction'] else 'wait':>10} {ms:6.0f}")
print(f"{right}/8 correct. Eight synthetic clips show the idea, not the accuracy.")
