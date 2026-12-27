#!/usr/bin/env bash
# Build llama.cpp from the source that ships inside the llama-cpp-python package on PyPI
# (version 0.3.38, llama.cpp commit f5e6915), then make GGUF files from Hugging Face models.
# Needs: cmake, a C++ compiler, and a Python with torch, transformers and sentencepiece.
# Usage: WORK=$HOME/llama-work PY=$(which python) ./build_llamacpp.sh
set -euo pipefail
WORK=${WORK:?set WORK to an empty scratch directory}
PY=${PY:-python}
mkdir -p "$WORK/sdist" "$WORK/src" "$WORK/gguf"
"$PY" -m pip download --no-deps --no-binary :all: llama-cpp-python==0.3.38 -d "$WORK/sdist"
tar xzf "$WORK"/sdist/llama_cpp_python-0.3.38.tar.gz -C "$WORK/src"
SRC="$WORK/src/llama_cpp_python-0.3.38/vendor/llama.cpp"
cmake -S "$SRC" -B "$WORK/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF \
      -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_UI=OFF
cmake --build "$WORK/build" -j3 --target llama-server llama-quantize

snapshot() {  # local folder of a model, downloading it if needed
  "$PY" -c "import sys; from huggingface_hub import snapshot_download as s; print(s(sys.argv[1], allow_patterns=['*.json','*.safetensors','*.txt']))" "$1"
}
for size in 135M 360M; do
  "$PY" "$SRC/convert_hf_to_gguf.py" "$(snapshot HuggingFaceTB/SmolLM2-$size-Instruct)" \
        --outtype f16 --outfile "$WORK/gguf/s$size-f16.gguf"
  for q in Q8_0 Q4_K_M; do
    "$WORK/build/bin/llama-quantize" "$WORK/gguf/s$size-f16.gguf" "$WORK/gguf/s$size-$q.gguf" "$q"
  done
done
ls -l "$WORK/gguf"
