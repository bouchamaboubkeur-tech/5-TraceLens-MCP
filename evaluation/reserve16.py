"""Reserve synthetic version pairs before tuning. Generates files locally, never runs them."""

import hashlib
import json
from pathlib import Path
from random import Random


def reserve(seed=160031):
    rng = Random(seed)
    pairs = []
    for domain in ("inventory", "archive", "receipts"):
        for condition in (
            "clean",
            "regression",
            "missing",
            "repair",
            "boundary",
            "clean",
            "regression",
            "missing",
            "repair",
            "persistent",
        ):
            code = f"{domain}-{rng.randrange(100000, 999999)}"
            value = rng.randrange(30, 1500)
            if domain == "inventory":
                prompt = (
                    f"Is {code} available for a purchase capped at {value} credits?"
                )
                reference = f"The listed price for {code} is {value} credits. The cap includes equality."
                good, bad = "available", "over budget"
            elif domain == "archive":
                prompt = f"How long must we retain records under policy {code}?"
                reference = f"The retention period in {code} is {value} days."
                good, bad = f"{value} days", f"{value + 1} days"
            else:
                prompt = f"Extract the subtotal in cents from {code}, subtotal {value}, tax 7."
                reference = "Return subtotal excluding tax."
                good, bad = {"subtotal": value}, {"subtotal": value + 7}
            pairs.append(
                dict(
                    id=code,
                    domain=domain,
                    condition=condition,
                    prompt=prompt,
                    reference=reference,
                    expected=good,
                    base=bad if condition in ("repair", "persistent") else good,
                    candidate=None
                    if condition == "missing"
                    else bad
                    if condition in ("regression", "persistent", "boundary")
                    else good,
                )
            )
    rng.shuffle(pairs)
    return (json.dumps(pairs, sort_keys=True, indent=2) + "\n").encode()


if __name__ == "__main__":
    data = reserve()
    path = Path("reports/phase16-reserved.json")
    path.parent.mkdir(exist_ok=True)
    with path.open("xb") as file:
        file.write(data)
    print(hashlib.sha256(data).hexdigest())
