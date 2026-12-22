"""Compare the six archived single studies with their frozen results, without writes."""

import json
from importlib import import_module

from . import direction_study
from .verify_research_checkpoint import CACHE, MARKET, SOLO, check, read, verify


def replay():
    verify(private=True)
    for study, engine in SOLO.items():
        mod = import_module("backend.research." + engine + "_study")
        if engine == "risk":
            plan, periods = mod.inputs()
            args = (direction_study.load_spy(plan), plan, periods)
        elif engine in ("direction", "momentum"):
            plan = mod.plan() if engine == "direction" else mod.inputs()
            args = (direction_study.load_spy(plan), plan)
        elif engine == "iv":
            plan = mod.plan()
            prices = mod.data.load()
            check(mod.data.identity(prices) == plan["normalized_sha256"], study)
            args = (prices, plan)
        else:
            args = (read(CACHE / engine / (study + "-input.json")), mod.plan())
        scores, _ = mod.evaluate(*args)
        expected = read(MARKET / (study + "-v1.result.json"))
        check(json.loads(json.dumps(scores, allow_nan=False)) == expected["scores"], study + " scores differ")
        print(study, "exact score replay", flush=True)


if __name__ == "__main__":
    replay()
