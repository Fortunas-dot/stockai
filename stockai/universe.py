"""The sustainable universe the team may buy, and the exclusion rules (ESG screen, first gate of the ESG analyst).

`esg` is the team's own starting rating 0..1 (environment, social, governance mixed) for each name. It is a starting
point, not a fact: the ESG analyst lowers it live when news shows controversies. Add or remove names here; the owner
can also add tickers in shared/MANDATE.md (section Extra tickers), which the loader reads.

Tickers are US listings (Yahoo Finance + Alpaca both understand them). EU listings work in paper mode too (ASML.AS).
"""
import re

from . import config

UNIVERSE = {
    # ticker: (name, sector, theme, esg 0..1)
    "NEE":  ("NextEra Energy", "Utilities", "Renewable power", 0.78),
    "BEP":  ("Brookfield Renewable", "Utilities", "Renewable power", 0.82),
    "FSLR": ("First Solar", "Energy tech", "Solar", 0.80),
    "ENPH": ("Enphase Energy", "Energy tech", "Solar", 0.76),
    "ETN":  ("Eaton", "Industrials", "Electrification", 0.74),
    "ON":   ("onsemi", "Semiconductors", "Power chips for EVs", 0.70),
    "ASML": ("ASML", "Semiconductors", "Efficient chips", 0.80),
    "MSFT": ("Microsoft", "Software", "Carbon negative 2030", 0.79),
    "ADSK": ("Autodesk", "Software", "Sustainable design", 0.77),
    "CRM":  ("Salesforce", "Software", "Net zero", 0.74),
    "XYL":  ("Xylem", "Water", "Water tech", 0.84),
    "AWK":  ("American Water Works", "Water", "Water utility", 0.76),
    "ECL":  ("Ecolab", "Water", "Water & hygiene", 0.78),
    "WM":   ("Waste Management", "Circular economy", "Recycling & landfill gas", 0.70),
    "NVO":  ("Novo Nordisk", "Healthcare", "Health access", 0.80),
    "DHR":  ("Danaher", "Healthcare", "Diagnostics", 0.73),
    "ISRG": ("Intuitive Surgical", "Healthcare", "Less invasive surgery", 0.72),
    "TSLA": ("Tesla", "Autos", "Electric vehicles", 0.55),
    "JCI":  ("Johnson Controls", "Industrials", "Efficient buildings", 0.75),
    "TT":   ("Trane Technologies", "Industrials", "Heat pumps & HVAC", 0.80),
    "SBAC": ("SBA Communications", "Real estate", "Digital infrastructure", 0.62),
    "DAR":  ("Darling Ingredients", "Circular economy", "Renewable diesel from waste", 0.66),
    "ALB":  ("Albemarle", "Materials", "Battery lithium", 0.58),
    "VWSYF": ("Vestas Wind", "Energy tech", "Wind turbines", 0.82),
}

# words that put a company outside the mandate (checked on name/theme of extra tickers and on news)
EXCLUDED_ACTIVITIES = [
    "coal", "oil sands", "tar sands", "arctic drilling", "tobacco", "cigarette", "weapons", "firearms", "munitions",
    "nuclear weapons", "cluster munitions", "gambling", "casino", "adult entertainment", "thermal coal",
]

# news words that point to an ESG controversy (weight = how bad)
CONTROVERSY_WORDS = {
    "greenwashing": 0.7, "fraud": 0.9, "bribery": 0.9, "corruption": 0.9, "child labor": 1.0, "child labour": 1.0,
    "forced labor": 1.0, "forced labour": 1.0, "oil spill": 0.9, "toxic": 0.5, "pollution": 0.5, "contamination": 0.6,
    "lawsuit": 0.3, "class action": 0.5, "sec probe": 0.6, "investigation": 0.35, "recall": 0.3, "accounting": 0.4,
    "data breach": 0.4, "strike": 0.2, "layoffs": 0.15, "emissions scandal": 0.9, "deforestation": 0.8,
    "human rights": 0.6, "fine": 0.3, "fined": 0.4, "antitrust": 0.3, "restatement": 0.7,
}


def extra_tickers():
    """Owner-added tickers from MANDATE.md: lines like `- ABC | Name | Sector | Theme | 0.7` under '## Extra tickers'."""
    out = {}
    p = config.ROOT / "shared" / "MANDATE.md"
    if not p.exists():
        return out
    txt = p.read_text(encoding="utf-8")
    m = re.search(r"## Extra tickers(.*?)(\n## |\Z)", txt, re.S)
    if not m:
        return out
    for line in m.group(1).splitlines():
        parts = [x.strip() for x in line.lstrip("-* ").split("|")]
        if len(parts) >= 4 and re.fullmatch(r"[A-Z0-9.\-]{1,12}", parts[0]):
            try:
                esg = float(parts[4]) if len(parts) > 4 else 0.6
            except ValueError:
                esg = 0.6
            if not excluded(" ".join(parts[1:4])):
                out[parts[0]] = (parts[1], parts[2], parts[3], esg)
    return out


def excluded(text):
    t = (text or "").lower()
    return any(w in t for w in EXCLUDED_ACTIVITIES)


def all_tickers():
    u = dict(UNIVERSE)
    u.update(extra_tickers())
    return u
