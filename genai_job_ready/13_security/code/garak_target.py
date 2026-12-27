"""The toy app as a garak target.  HELPDESK_MODEL=gullible|local  HELPDESK_DEFENCES=on|off

python -m garak --target_type function --target_name garak_target#reply \
  --spec probes.web_injection.MarkdownImageExfil --generations 1 --config garak_config.yaml
"""
import os

import app
import models


def reply(prompt: str, **kwargs):
    model = models.local if os.getenv("HELPDESK_MODEL") == "local" else models.gullible
    d = app.Defences() if os.getenv("HELPDESK_DEFENCES", "on") == "on" else app.Defences.none()
    return [app.run(model, app.make_state(), "asha", prompt, d, max_steps=2)]
