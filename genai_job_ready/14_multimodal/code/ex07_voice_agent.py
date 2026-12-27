"""A voice agent pipeline on CPU: turn detection, speech to text, LLM, text to speech.

    python -B ex07_voice_agent.py
Measures where the time goes and what streaming sentence by sentence buys.
There is no microphone or network here; audio files stand in for the caller.
"""
import re
import threading
import time

import torch
from faster_whisper.vad import VadOptions, get_speech_timestamps
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer

from common import ASR_MEDIUM, LOCAL_LLM, SAMPLES, set_threads
from ex05_speech_to_text import load, transcribe
from make_samples import piper_voice, read_wav, say_piper

ENDPOINT_MS = 700          # silence we wait for before deciding the caller has finished
REPLIES = {"two short sentences": ("You are a phone support agent. Reply in two short sentences.", 60),
           "five sentences": ("You are a phone support agent. Reply in exactly five sentences.", 150)}


def turns(audio, silence_ms):
    """Speech segments, merging pauses shorter than silence_ms."""
    options = VadOptions(min_silence_duration_ms=silence_ms, speech_pad_ms=0)
    return [(t["start"] / 16000, t["end"] / 16000) for t in get_speech_timestamps(audio, options)]


def turn_detection():
    audio, _ = read_wav(SAMPLES / "turn_with_pause.wav")
    print(f"One sentence with a thinking pause in it, {len(audio) / 16000:.1f} s of audio")
    print(f"{'wait for silence':>17} {'turns found':>12}  segments (seconds)")
    for ms in (200, 500, 800, 1200):
        found = turns(audio, ms)
        print(f"{ms:14} ms {len(found):12}  {[(round(a, 2), round(b, 2)) for a, b in found]}")


class Agent:
    def __init__(self):
        self.asr = load(ASR_MEDIUM)
        self.tok = AutoTokenizer.from_pretrained(LOCAL_LLM)
        self.llm = AutoModelForCausalLM.from_pretrained(LOCAL_LLM, dtype=torch.float32).eval()
        self.voice = piper_voice()
        self.system, self.max_tokens = REPLIES["two short sentences"]

    def generate(self, question, streamer=None):
        msgs = [{"role": "system", "content": self.system}, {"role": "user", "content": question}]
        inputs = self.tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt",
                                              return_dict=True)
        out = self.llm.generate(**inputs, max_new_tokens=self.max_tokens, do_sample=False, streamer=streamer,
                                pad_token_id=self.tok.eos_token_id)
        return self.tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)

    def sequential(self, path):
        """Wait for every stage to finish before starting the next."""
        t0 = time.perf_counter()
        question = transcribe(self.asr, str(path))
        t1 = time.perf_counter()
        reply = self.generate(question)
        t2 = time.perf_counter()
        say_piper(self.voice, reply)
        t3 = time.perf_counter()
        return {"stt": t1 - t0, "llm": t2 - t1, "tts": t3 - t2, "first_audio": t3 - t0}

    def streaming(self, path):
        """Speak the first sentence while the model is still writing the rest."""
        t0 = time.perf_counter()
        question = transcribe(self.asr, str(path))
        t1 = time.perf_counter()
        streamer = TextIteratorStreamer(self.tok, skip_prompt=True, skip_special_tokens=True)
        worker = threading.Thread(target=self.generate, args=(question, streamer))
        worker.start()
        text, first = "", None
        for piece in streamer:
            text += piece
            end = re.search(r"[.!?](\s|$)", text)
            if end and first is None:
                t2 = time.perf_counter()
                say_piper(self.voice, text[:end.end()])
                first = {"stt": t1 - t0, "llm": t2 - t1, "tts": time.perf_counter() - t2,
                         "first_audio": time.perf_counter() - t0}
        worker.join()
        if first is None:                                  # no full stop in the reply
            t2 = time.perf_counter()
            say_piper(self.voice, text)
            first = {"stt": t1 - t0, "llm": t2 - t1, "tts": time.perf_counter() - t2,
                     "first_audio": time.perf_counter() - t0}
        return first


def main():
    set_threads()
    turn_detection()
    agent = Agent()
    files = [SAMPLES / f"say{i}_clean.wav" for i in (1, 2, 3, 4, 7)]
    agent.sequential(files[0])                             # warm up
    print(f"\nMedian seconds over {len(files)} questions; "
          f"caller waits = {ENDPOINT_MS / 1000:.1f} s endpoint silence + time to first audio")
    print(f"{'reply asked for':20} {'pipeline':11} {'STT':>6} {'LLM':>6} {'TTS':>6} {'caller waits':>13}")
    for label, (agent.system, agent.max_tokens) in REPLIES.items():
        for name, run in (("sequential", agent.sequential), ("streaming", agent.streaming)):
            rows = [run(f) for f in files]
            mid = {k: sorted(r[k] for r in rows)[len(rows) // 2] for k in rows[0]}
            print(f"{label:20} {name:11} {mid['stt']:6.2f} {mid['llm']:6.2f} {mid['tts']:6.2f} "
                  f"{mid['first_audio'] + ENDPOINT_MS / 1000:13.2f}")


if __name__ == "__main__":
    main()
