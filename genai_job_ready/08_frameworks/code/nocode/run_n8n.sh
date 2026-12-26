#!/bin/sh
# Import and run the workflow against the local fake model. Needs Node 24 and n8n.
#   npm install -g n8n@2.50.20
#   (in another terminal)  python ../fake_llm.py 8766
#   sh run_n8n.sh
export N8N_USER_FOLDER="${N8N_USER_FOLDER:-$(mktemp -d)}"
export N8N_DIAGNOSTICS_ENABLED=false N8N_VERSION_NOTIFICATIONS_ENABLED=false
export N8N_TEMPLATES_ENABLED=false N8N_PERSONALIZATION_ENABLED=false
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
here=$(dirname "$0")
n8n import:credentials --input="$here/n8n_credential.json" &&
n8n import:workflow --input="$here/n8n_order_agent.json" &&
n8n execute --id=ch8OrderAgent01
