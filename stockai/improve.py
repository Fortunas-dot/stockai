"""Improvement moments: every attempt to make the team better, with its evidence and what came of it.

Life of an improvement:
  proposed  -> by the reviewer's reflection (Claude) or the brain itself; owner-only ones wait for a decision
  testing   -> being checked on data the change was not trained on (shadow test)
  adopted   -> it beat the current way on that held-out data, so the team uses it now
  rejected  -> it did not beat the current way; nothing changed (still written down, so it is not retried blindly)
  approved / dismissed -> the owner's answer to a proposal (numbers then change in config.py by hand)
After adoption the reviewer checks again once enough new predictions are judged: follow-up "held" or "did not hold".
"""
import uuid

from . import store

FILE = "improvements.json"


def all_():
    return store.load(FILE, []) or []


def add(title, kind, hypothesis, status, by, evidence=None, before=None, after=None):
    items = all_()
    it = {"id": "i_" + uuid.uuid4().hex[:8], "t": store.now(), "day": store.day(), "title": title, "kind": kind,
          "hypothesis": hypothesis, "status": status, "by": by, "evidence": evidence or {}, "before": before,
          "after": after, "followup": None}
    items.append(it)
    store.save(FILE, items[-500:])
    store.journal("improvement", by, f"[{status}] {title}", {"id": it["id"]})
    return it


def update(iid, **kw):
    items = all_()
    for it in items:
        if it["id"] == iid:
            it.update(kw)
            store.save(FILE, items)
            return it
    return None
