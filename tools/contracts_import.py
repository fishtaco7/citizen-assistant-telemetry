"""Build cockpit/data/contracts.json after a patch.

    python -m tools.contracts_import game-contracts.json game-blueprints.json

Both files come from https://github.com/voidput/sc-gamedata-dumps (data/).
Blueprint names are taken from cockpit/data/blueprint_crafting.json, so they
match the Blueprints tab.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "cockpit" / "data"


def main(contracts_file: str, blueprints_file: str) -> None:
    raw = json.loads(Path(contracts_file).read_text(encoding="utf-8"))
    pools_raw = json.loads(Path(blueprints_file).read_text(encoding="utf-8"))
    crafting = json.loads((DATA / "blueprint_crafting.json")
                          .read_text(encoding="utf-8"))["crafting"]
    names = {row["tag"].casefold(): name for name, row in crafting.items()}
    pools, missing = {}, 0
    for pool in pools_raw["rewardPools"]:
        known = [names.get(row["blueprint"].casefold())
                 for row in pool["blueprints"]]
        missing += known.count(None)
        pools[pool["name"]] = list(dict.fromkeys(filter(None, known)))
    out, used = {}, set()
    for row in raw["contracts"]:
        results = row.get("results") or {}
        ranks = [rep for rep in results.get("reputation") or []
                 if rep["amount"] > 0]
        own = [rep for rep in ranks if rep["scope"] != "Guild"] or ranks
        entry = {"kind": (row.get("missionType") or "").split(".")[-1]
                 .replace("_", " "),
                 "giver": row.get("contractor") or "",
                 "rep": own[0]["amount"] if own else 0,
                 "illegal": bool(row.get("illegal")),
                 "pay": (results.get("fixedReward") or {}).get("reward") or 0,
                 "pools": [pool["pool"] for pool in
                           results.get("blueprintPools") or []
                           if pools.get(pool["pool"])]}
        used.update(entry["pools"])
        out[row["id"]] = {key: value for key, value in entry.items() if value}
        for sub in row.get("subContracts") or []:
            out.setdefault(sub["id"], row["id"])
    (DATA / "contracts.json").write_text(json.dumps(
        {"source": "github.com/voidput/sc-gamedata-dumps, build "
                   + raw["_build"],
         "pools": {name: pools[name] for name in sorted(used)},
         "contracts": out}, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8")
    print(len(out), "contracts,", len(used), "pools,", missing,
          "blueprints without a name")


if __name__ == "__main__":
    main(*sys.argv[1:])
