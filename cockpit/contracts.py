"""What a contract gives: pay, reputation and the blueprints it can drop.

The game's log names the exact contract, and the game files say what it gives.
Most pay is worked out by the game's servers and is in neither, so the app
remembers what your own balance rose by when you finished that contract.
"""
from __future__ import annotations

import json
from collections import deque
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).with_name("data") / "contracts.json"


@lru_cache(maxsize=1)
def _tables() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def _entry(contract: str) -> dict:
    entry = _tables()["contracts"].get(contract)
    if isinstance(entry, str):          # a variant of another contract
        entry = _tables()["contracts"].get(entry)
    return entry or {}


def facts(contract: str, owned, paid: dict) -> dict:
    """``owned`` has the lower-case names of the blueprints you have."""
    entry = _entry(contract) if contract else {}
    names = dict.fromkeys(name for pool in entry.get("pools", ())
                          for name in _tables()["pools"][pool])
    blueprints = [{"name": name, "owned": name.casefold() in owned}
                  for name in names]
    blueprints.sort(key=lambda row: row["owned"])       # what you miss first
    fixed = entry.get("pay", 0)
    return {"kind": entry.get("kind", ""), "giver": entry.get("giver", ""),
            "rep": entry.get("rep", 0),
            "illegal": entry.get("illegal", False),
            "pay": fixed or paid.get(contract, 0),
            "paidBefore": not fixed and contract in paid,
            "blueprints": blueprints,
            "missing": sum(not row["owned"] for row in blueprints)}


class PayWatch:
    """Learns the pay of a contract from the balance around its end."""
    BEFORE, AFTER = 3.0, 8.0            # seconds the payment may be off

    def __init__(self):
        self._balances: deque = deque(maxlen=40)        # (when, balance)
        self._finished: list[tuple[float, str]] = []
        self._settled: set[str] = set()

    def balance(self, now: float, value: int | None) -> None:
        if value is None:
            self._balances.clear()
        elif not self._balances or self._balances[-1][1] != value:
            self._balances.append((now, value))

    def finished(self, now: float, contract: str) -> None:
        self._finished.append((now, contract))

    def settle(self, now: float) -> dict[str, int]:
        """Contract -> pay, for those whose payment is clear by now."""
        out = {}
        for when, contract in self._finished:
            if contract in self._settled or now < when + self.AFTER:
                continue
            self._settled.add(contract)
            near = [row for row in self._finished
                    if abs(row[0] - when) < self.BEFORE + self.AFTER]
            earlier = [value for at, value in self._balances
                       if at <= when - self.BEFORE]
            later = [value for at, value in self._balances
                     if when - self.BEFORE < at <= when + self.AFTER]
            # One rise, one contract: anything else could be other money.
            if (len(near) == 1 and earlier and len(later) == 1
                    and later[0] > earlier[-1]):
                out[contract] = later[0] - earlier[-1]
        # Kept a while, so a second contract right after is noticed.
        self._finished = [row for row in self._finished
                          if now < row[0] + 3 * self.AFTER]
        self._settled &= {row[1] for row in self._finished}
        return out
