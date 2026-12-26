#!/bin/sh
# Run untrusted (for example model-written) code in a locked-down container.
BOX="--rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges --memory 256m --pids-limit 64 --cpus 1 --user 65534"
IMAGE=python:3.13-slim
docker run $BOX $IMAGE python -c "print(sum(range(10)))"
docker run $BOX $IMAGE python -c "import urllib.request as u; u.urlopen('https://example.com', timeout=3)" 2>&1 | tail -1
docker run $BOX $IMAGE python -c "open('/app.txt','w')" 2>&1 | tail -1
docker run $BOX $IMAGE python -c "x = bytearray(10**9)"; echo "exit $? (137 = killed for memory)"
