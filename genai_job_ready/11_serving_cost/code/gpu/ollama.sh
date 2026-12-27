# NOT RUN (ollama.com is blocked in the writing environment). Commands from the Ollama
# repository README and docs/faq.mdx, read on 2026-12-27.
curl -fsSL https://ollama.com/install.sh | sh
OLLAMA_NUM_PARALLEL=4 OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_MAX_QUEUE=128 ollama serve &
sleep 3   # let the server start before the next command
ollama create support -f Modelfile
ollama run support "How do I reset my password?"
python ../loadtest.py --url http://127.0.0.1:11434 --model support --requests 16 --concurrency 4
