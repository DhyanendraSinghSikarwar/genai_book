"""DRILL=1 makes the tests use your files in practice/ instead of the solutions.

A drill you have not created is loaded as an empty stub, so its tests fail.
"""
import importlib.util
import os
import sys
import types
from pathlib import Path

if os.environ.get("DRILL"):
    # Load by file path: pytest puts this folder first on sys.path, so editing
    # sys.path here would silently test the solutions instead of your code.
    from make_stubs import DRILLS, HERE, stub

    for name in DRILLS:
        path = HERE / "practice" / f"{name}.py"
        if path.exists():
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        else:
            module = types.ModuleType(name)
            sys.modules[name] = module
            exec(stub((HERE / f"{name}.py").read_text()), module.__dict__)
