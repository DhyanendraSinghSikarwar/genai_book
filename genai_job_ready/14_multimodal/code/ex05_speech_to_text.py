"""Speech to text with faster-whisper: accuracy, speed, noise and silence.

    python -B ex05_speech_to_text.py
The audio is synthetic (made by make_samples.py), which is easier than real
speech. Treat the error rates as a lower bound.
"""
import json
import time

import numpy as np
from faster_whisper import WhisperModel

from common import ASR_MEDIUM, ASR_SMALL, SAMPLES, THREADS
from make_samples import add_noise, read_wav
from metrics import normalise, wer

UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
NUMBER = {**{w: i for i, w in enumerate(UNITS)}, **TENS}
SCALE = {"hundred": 100, "thousand": 1000}


def words_to_digits(text):
    """'five hundred and three' -> '503', 'four seven two nine' -> '4729'."""
    words, out, run = normalise(text.replace("-", " ")).split() + [""], [], []
    for i, w in enumerate(words):
        if w in NUMBER or w in SCALE or (w == "and" and run and run[-1] in SCALE and words[i + 1] in NUMBER):
            run.append(w)
            continue
        if run:
            out.append(value(run))
            run = []
        out.append(w)
    return " ".join(out).strip()


def value(run):
    if len(run) > 1 and all(w in UNITS[:10] for w in run):         # digits read one by one
        return "".join(str(NUMBER[w]) for w in run)
    total = part = 0
    for w in run:
        if w == "hundred":
            part = max(part, 1) * 100
        elif w == "thousand":
            total, part = total + max(part, 1) * 1000, 0
        elif w != "and":
            part += NUMBER[w]
    return str(total + part)


def transcribe(model, audio, **kwargs):
    # temperature=0.0 switches off the random retry, so runs repeat
    segments, _ = model.transcribe(audio, language="en", beam_size=1, temperature=0.0, **kwargs)
    return " ".join(s.text.strip() for s in segments)


def load(name):
    return WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=THREADS)


def main():
    sentences = json.loads((SAMPLES / "sentences.json").read_text())
    print(f"{'model':16} {'noise':7} {'WER raw':>8} {'WER numbers fixed':>18} {'x real time':>12}")
    models = {name.split("-", 2)[2]: load(name) for name in (ASR_SMALL, ASR_MEDIUM)}
    worst = {}
    for label, model in models.items():
        transcribe(model, str(SAMPLES / "say0_clean.wav"))           # warm up
        for noise in ("clean", "snr10", "snr0"):
            raw = fixed = seconds = spent = 0.0
            for i, reference in enumerate(sentences):
                audio, rate = read_wav(SAMPLES / f"say{i}_{noise}.wav")
                start = time.perf_counter()
                text = transcribe(model, audio)
                spent += time.perf_counter() - start
                seconds += len(audio) / rate
                raw += wer(reference, text)
                e = wer(words_to_digits(reference), words_to_digits(text))
                fixed += e
                if label == "base.en" and noise == "snr0" and e > worst.get("e", 0):
                    worst = {"e": e, "ref": reference, "got": text}
            n = len(sentences)
            print(f"{label:16} {noise:7} {raw / n:8.1%} {fixed / n:18.1%} {seconds / spent:12.1f}")
    if worst:
        print(f"\nWorst base.en sentence at 0 dB:\n  said  {worst['ref']}\n  heard {worst['got']}")

    print("\nOne change: give the decoder the words it should expect (clean audio)")
    words = "rupees paise Priya account number invoice refund photographs"
    for label, model in models.items():
        errors = {}
        for setting, kwargs in (("without", {}), ("with", {"hotwords": words})):
            errors[setting] = sum(
                wer(words_to_digits(ref), words_to_digits(transcribe(model, str(SAMPLES / f"say{i}_clean.wav"), **kwargs)))
                for i, ref in enumerate(sentences)) / len(sentences)
        print(f"  {label:8} WER without hotwords {errors['without']:.1%}, with hotwords {errors['with']:.1%}")

    print("\nAudio with no speech (5 seconds each):")
    rng = np.random.default_rng(0)
    t = np.arange(5 * 16000) / 16000
    quiet = {"silence": np.zeros(5 * 16000), "noise": rng.normal(0, 0.05, 5 * 16000),
             "tone": 0.3 * np.sin(2 * np.pi * 440 * t)}
    for name, audio in quiet.items():
        audio = audio.astype(np.float32)
        for label, model in models.items():
            plain = transcribe(model, audio)
            gated = transcribe(model, audio, vad_filter=True)
            print(f"  {name:8} {label:8} without VAD {plain[:45]!r:50} with VAD {gated[:30]!r}")


if __name__ == "__main__":
    assert words_to_digits("error five hundred and three") == "error 503"
    assert words_to_digits("number four seven two nine") == "number 4729"
    assert words_to_digits("one thousand two hundred and four rupees and fifty paise") == "1204 rupees and 50 paise"
    main()
