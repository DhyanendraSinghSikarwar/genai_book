"""Why a model file is code, and two cheap checks. The "payload" here only creates an empty file."""
import hashlib
import pickle
import tempfile
from pathlib import Path

from picklescan.scanner import scan_file_path
from safetensors.numpy import load_file, save_file
import numpy as np


class Surprise:
    def __init__(self, marker):
        self.marker = marker

    def __reduce__(self):                       # pickle calls this function while LOADING
        return (open, (self.marker, "w"))


class Obvious:
    def __reduce__(self):
        import os
        return (os.system, ("true",))           # scanned only, never loaded


def scan(path):
    result = scan_file_path(str(path))
    return f"{result.issues_count} issue(s) " + str(
        [f"{g.module}.{g.name}:{g.safety.value}" for g in result.globals])


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_verified(path, expected):
    """Refuse a file whose hash is not the one you reviewed."""
    if sha256(path) != expected:
        raise ValueError("hash mismatch: do not load")
    return load_file(path)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        marker = Path(folder) / "i_ran_code"
        bad = Path(folder) / "model.pkl"
        bad.write_bytes(pickle.dumps({"weights": Surprise(str(marker))}))
        print("scanner, open():     ", scan(bad))
        other = Path(folder) / "other.pkl"
        other.write_bytes(pickle.dumps(Obvious()))
        print("scanner, os.system():", scan(other))
        print("before load, code ran:", marker.exists())
        pickle.loads(bad.read_bytes())          # never do this with a file you do not trust
        print("after load, code ran: ", marker.exists())

        good = Path(folder) / "model.safetensors"
        save_file({"weights": np.zeros(4, dtype=np.float32)}, str(good))
        reviewed = sha256(good)
        print("safetensors loads:", list(load_verified(good, reviewed)))
        good.write_bytes(good.read_bytes()[:-1] + b"\x01")
        try:
            load_verified(good, reviewed)
        except ValueError as error:
            print("tampered file:", error)
