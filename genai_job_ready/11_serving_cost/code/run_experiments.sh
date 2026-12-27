#!/usr/bin/env bash
# llama.cpp experiments on CPU. One change at a time. Usage:
#   WORK=$HOME/llama-work PY=$(which python) ./run_experiments.sh [quant|batch|prefix|spec|rate|gateway]...
set -euo pipefail
WORK=${WORK:?set WORK to the directory used by build_llamacpp.sh}
PY=${PY:-python}
HERE=$(cd "$(dirname "$0")" && pwd)
BIN="$WORK/build/bin/llama-server"
G="$WORK/gguf"
T=${THREADS:-2}
PIDS=()
stop() { for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null && wait "$p" 2>/dev/null || true; done; PIDS=(); }
trap stop EXIT

start() {  # start PORT MODEL [flags...]; only processes started here are stopped
  local port=$1 model=$2; shift 2
  "$BIN" -m "$model" --host 127.0.0.1 --port "$port" -t "$T" "$@" >"$WORK/server-$port.log" 2>&1 &
  PIDS+=($!)
  for _ in $(seq 120); do
    kill -0 "${PIDS[-1]}" 2>/dev/null || { tail -5 "$WORK/server-$port.log"; exit 1; }
    curl -sf --noproxy '*' "http://127.0.0.1:$port/health" >/dev/null && return 0
    sleep 1
  done
  echo "server did not start"; exit 1
}
load() { "$PY" "$HERE/loadtest.py" --url http://127.0.0.1:8081 "$@"; }

[ $# -gt 0 ] || set -- quant batch prefix spec rate gateway
for exp in "$@"; do
  case $exp in
    quant)
      for q in f16 Q8_0 Q4_K_M; do
        start 8081 "$G/s360M-$q.gguf" -c 2048 -np 1
        load --requests 2 --max-tokens 8 >/dev/null   # warm-up
        echo "$q $(du -m "$G/s360M-$q.gguf" | cut -f1)MiB $(load --requests 6 --max-tokens 64)"
        echo "$q $("$PY" "$HERE/quality.py" http://127.0.0.1:8081 qa)"
        stop
      done ;;
    batch)  # same requests; 1 slot, 4 slots, 8 slots
      for np in 1 4 8; do
        start 8081 "$G/s360M-Q8_0.gguf" -c 8192 -np $np
        load --requests 2 --max-tokens 8 >/dev/null
        echo "slots=$np $(load --requests 16 --concurrency 8 --max-tokens 32)"
        stop
      done ;;
    prefix)  # a long shared instruction before every request
      PREFIX="$("$PY" -c "print(' '.join(f'Rule {i}: answer politely, cite the policy and never guess.' for i in range(1, 41)))") "
      for flag in --no-cache-prompt --cache-prompt; do
        start 8081 "$G/s360M-Q8_0.gguf" -c 4096 -np 1 $flag
        load --requests 1 --max-tokens 8 --prefix "$PREFIX" >/dev/null
        echo "$flag $(load --requests 8 --max-tokens 8 --prefix "$PREFIX")"
        stop
      done ;;
    spec)
      for name in none draft ngram; do
        case $name in
          none)  extra=() ;;
          draft) extra=(--spec-type draft-simple -md "$G/s135M-Q8_0.gguf") ;;
          ngram) extra=(--spec-type ngram-simple) ;;
        esac
        start 8081 "$G/s360M-Q8_0.gguf" -c 2048 -np 1 "${extra[@]}"
        "$PY" "$HERE/quality.py" http://127.0.0.1:8081 spec >/dev/null
        "$PY" "$HERE/quality.py" http://127.0.0.1:8081 spec | sed "s/^/$name /"
        stop
      done ;;
    rate)  # open loop against 4 slots
      start 8081 "$G/s360M-Q8_0.gguf" -c 8192 -np 4
      load --requests 2 --max-tokens 8 >/dev/null
      for r in 0.25 0.5 1 2; do echo "rate=$r $(load --requests 24 --rate $r --max-tokens 32)"; done
      stop ;;
    gateway)
      start 8081 "$G/s135M-Q8_0.gguf" -c 2048 -np 1
      start 8082 "$G/s360M-Q8_0.gguf" -c 2048 -np 1
      (cd "$HERE" && "$PY" gateway.py)
      stop ;;
  esac
done
