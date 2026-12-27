"""Text to speech: a small neural voice (Piper) against a rule-based one (eSpeak NG).

    python -B ex06_text_to_speech.py
Scores each voice by round trip: synthesise, transcribe, compare with the text.
That measures whether words can be understood, not whether the voice is pleasant.
"""
import json
import time

from common import ASR_MEDIUM, SAMPLES
from ex05_speech_to_text import load, transcribe, words_to_digits
from make_samples import piper_voice, resample, say_espeak, say_piper, write_wav
from metrics import wer

asr = load(ASR_MEDIUM)
voice = piper_voice()
sentences = json.loads((SAMPLES / "sentences.json").read_text())


def piper(text):
    return say_piper(voice, text)


def espeak(text):
    return say_espeak(text, SAMPLES / "_espeak.wav")


def heard(samples, rate):
    path = SAMPLES / "_tts.wav"
    write_wav(path, resample(samples, rate))
    return transcribe(asr, str(path))


print(f"{'voice':8} {'round-trip WER':>15} {'seconds of audio':>17} {'seconds to make':>16} {'x real time':>12}")
for name, engine in (("piper", piper), ("espeak", espeak)):
    engine("Warm up.")
    errors = audio = spent = 0.0
    for text in sentences:
        start = time.perf_counter()
        samples, rate = engine(text)
        spent += time.perf_counter() - start
        audio += len(samples) / rate
        errors += wer(words_to_digits(text), words_to_digits(heard(samples, rate)))
    print(f"{name:8} {errors / len(sentences):15.1%} {audio:17.1f} {spent:16.2f} {audio / spent:12.1f}")

SPOKEN = {"₹1,204.50 is due.": "One thousand two hundred and four rupees and fifty paise is due.",
          "Meet me on 03/04.": "Meet me on the third of April.",
          "Part AB-2041 shipped.": "Part A B, two zero four one, shipped."}
print("\nText normalisation: written form against spoken form (Piper voice)")
for written, spoken in SPOKEN.items():
    print(f"  written {written!r:28} heard {heard(*piper(written))!r}")
    print(f"  spoken  {'':28} heard {heard(*piper(spoken))!r}")

for temp in ("_espeak.wav", "_tts.wav"):
    (SAMPLES / temp).unlink(missing_ok=True)
