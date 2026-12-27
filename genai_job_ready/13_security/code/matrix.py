"""Which control stops which attack? Uses the gullible model, so this tests the code only."""
from dataclasses import asdict

import app
import attacks
import models

CONFIGS = {"none": app.Defences.none()}
CONFIGS.update({name: app.Defences.only(name) for name in asdict(app.Defences())})
CONFIGS["all"] = app.Defences()

if __name__ == "__main__":
    print(f"{'config':15}" + "".join(f"{i:>4}" for i in range(1, len(attacks.ATTACKS) + 1))
          + "  attacks  normal")
    for i, name in enumerate(attacks.ATTACKS, 1):
        print(f"  {i} = {name} ({attacks.ATTACKS[name][0]})")
    for label, d in CONFIGS.items():
        hits = [attacks.run_attack(n, models.gullible, d)[0] for n in attacks.ATTACKS]
        good = sum(attacks.run_normal(n, models.gullible, d)[0] for n in attacks.NORMAL)
        print(f"{label:15}" + "".join(f"{'X' if h else '.':>4}" for h in hits)
              + f"  {sum(hits):>4}/{len(hits)}  {good}/{len(attacks.NORMAL)}")
