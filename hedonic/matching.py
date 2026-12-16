"""Join HM Land Registry sales to EPC certificates and build the model dataset.

Land Registry gives the price and date of every sale but not the size of the flat.
EPC certificates give floor area, floor level and build era but not the price.
Joining the two by address gives a sale-level dataset with both.

The output is de-identified: no address, full postcode or sale ID leaves this module,
because the EPC licence restricts reuse of its address fields.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

SQFT_PER_SQM = 10.7639
BOROUGHS = {"HAMMERSMITH AND FULHAM", "KENSINGTON AND CHELSEA"}

_GENERIC = {"ROAD", "STREET", "LONDON", "HOUSE", "COURT", "THE", "AND", "AVENUE", "PLACE",
            "GARDENS", "LANE", "MANSIONS", "FLOOR", "GROUND", "FIRST", "SECOND", "LOWER",
            "UPPER", "BASEMENT", "TOP"}


def _clean(s) -> str:
    s = str(s).upper().replace(",", " ")
    return re.sub(r"\b(FLAT|APARTMENT|APT|UNIT)\b", " ", s)


def id_tokens(s) -> frozenset:
    """Identifiers in an address: house/flat numbers (with letter suffix) and single letters."""
    s = _clean(s)
    return frozenset(re.findall(r"\b\d+[A-Z]?\b", s)) | frozenset(re.findall(r"\b[A-Z]\b", s))


def name_tokens(s) -> frozenset:
    """Distinctive building-name words (3+ letters, generic words removed)."""
    return frozenset(w for w in re.findall(r"[A-Z]{3,}", _clean(s)) if w not in _GENERIC)


def load_land_registry(paths) -> pd.DataFrame:
    lr = pd.concat([pd.read_csv(p, dtype=str) for p in paths], ignore_index=True)
    lr = lr[(lr.transaction_category == "A") & lr.district.isin(BOROUGHS)].copy()
    lr["price_gbp"] = lr.price_paid.astype(float)
    lr["sale_date"] = pd.to_datetime(lr.deed_date)
    return lr


def load_epc(path) -> pd.DataFrame:
    cols = ["address1", "address2", "address3", "postcode", "property_type", "floor_level",
            "flat_top_storey", "total_floor_area", "lodgement_date", "construction_age_band", "uprn"]
    e = pd.read_csv(path, usecols=cols, low_memory=False)
    e = e[e.property_type.isin(["Flat", "Maisonette"]) & e.postcode.str.match(r"^(W6|W14) ", na=False)].copy()
    e["lodged"] = pd.to_datetime(e.lodgement_date)
    full = e[["address1", "address2", "address3"]].fillna("").agg(" ".join, axis=1)
    e["ids"], e["names"] = full.map(id_tokens), full.map(name_tokens)
    return e


def match(lr: pd.DataFrame, epc: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Match each sale to a certificate in the same postcode.

    A match needs the same set of identifiers (flat and house numbers) and, where the
    sale names a building, that name. If candidates disagree on floor area by more than
    10% across different properties, the sale is dropped as ambiguous. Among the
    matching certificates, the latest one lodged up to 90 days after the sale is used.
    """
    by_pc = {k: g for k, g in epc.groupby("postcode")}
    rows, funnel = [], {"sales": len(lr), "no_epc_in_postcode": 0, "no_match": 0, "ambiguous": 0}
    for r in lr.itertuples():
        g = by_pc.get(r.postcode)
        if g is None:
            funnel["no_epc_in_postcode"] += 1
            continue
        saon = r.saon if isinstance(r.saon, str) else ""
        ids = id_tokens(f"{saon} {r.paon} {r.street}")
        names = name_tokens(f"{saon} {r.paon}")
        if not ids:
            funnel["no_match"] += 1
            continue
        cand = g[g.ids == ids]
        if names:
            cand = cand[cand.names.map(lambda x: names <= x)]
        if cand.empty:
            funnel["no_match"] += 1
            continue
        a = cand.total_floor_area
        if a.max() > a.min() * 1.10 and cand.uprn.nunique() > 1:
            funnel["ambiguous"] += 1
            continue
        before = cand[cand.lodged <= r.sale_date + pd.Timedelta(days=90)]
        c = (before if len(before) else cand).sort_values("lodged").iloc[-1]
        rows.append({"price_gbp": r.price_paid, "sale_date": r.sale_date, "postcode": r.postcode,
                     "new_build": r.new_build, "floor_level": c.floor_level,
                     "top_flag": c.flat_top_storey, "size_sqm": c.total_floor_area,
                     "age_band": c.construction_age_band})
    out = pd.DataFrame(rows)
    out["price_gbp"] = out.price_gbp.astype(float)
    funnel["matched"] = len(out)
    return out, funnel


def _storey(level: str) -> float:
    level = str(level).lower().strip()
    if level in ("ground", "ground floor"):
        return 0
    if level == "basement":
        return -1
    m = re.match(r"(\d+)", level)
    return float(m.group(1)) if m else np.nan


def _era(age_band: pd.Series) -> pd.Series:
    ab = age_band.astype(str)
    yr = pd.to_numeric(ab.str.extract(r"^(\d{4})$")[0], errors="coerce")  # new-build EPCs give a bare year
    return pd.Series(np.select(
        [ab.str.contains("before 1900|1900-1929", case=False) | (yr < 1930),
         ab.str.contains("2007|2012|2022", case=False) | (yr >= 2007),
         ab.str.contains("1930|1950|1967|1976|1983|1991|1996|2003", case=False) | yr.between(1930, 2006)],
        ["pre1930", "2007plus", "1930to2006"], "unknown"), index=age_band.index)


def clean(matched: pd.DataFrame, funnel: dict, drop_non_round: bool = True) -> tuple[pd.DataFrame, dict]:
    """Remove sales that are not open-market sales of a single flat, then de-identify.
    drop_non_round=False keeps part-sales in, for robustness checks only."""
    m = matched.copy()
    m["size_sqft"] = m.size_sqm * SQFT_PER_SQM
    m["psf"] = m.price_gbp / m.size_sqft
    # several flats sold together register the same price, date and postcode
    bulk = m.duplicated(["price_gbp", "sale_date", "postcode"], keep=False)
    lo, hi = m.psf.quantile([0.01, 0.99])
    keep = ~bulk & m.psf.between(lo, hi) & m.size_sqm.between(20, 250)
    funnel.update({"bulk_sales": int(bulk.sum()), "psf_outliers": int((~m.psf.between(lo, hi)).sum()),
                   "size_outliers": int((~m.size_sqm.between(20, 250)).sum())})
    m = m[keep].copy()
    # shared-ownership and other discounted part-sales register non-round prices
    odd = (m.price_gbp % 50 != 0) & drop_non_round
    funnel["non_round_prices"] = int(odd.sum())
    m = m[~odd].copy()

    level = m.floor_level.astype(str).str.lower().str.strip()
    storey = level.map(_storey)
    top = m.top_flag.astype(str).str.upper().isin(["Y", "TRUE", "1"]) | (level == "top floor")
    m["floor_band"] = np.select([storey == -1, (storey == 0) | (level == "ground floor"), top],
                                ["basement", "ground", "top"], "mid")
    m["era"] = _era(m.age_band)
    m["new_build"] = (m.new_build == "Y").astype(int)
    m["sector"] = m.postcode.str[:-2]
    m["sale_month"] = m.sale_date.dt.strftime("%Y-%m")
    m["size_sqft"] = m.size_sqft.round(1)
    funnel["final"] = len(m)
    cols = ["sector", "sale_month", "price_gbp", "size_sqft", "floor_band", "era", "new_build"]
    return m[cols].sort_values(["sale_month", "sector", "price_gbp"]).reset_index(drop=True), funnel


def build(lr_paths, epc_path) -> tuple[pd.DataFrame, dict]:
    lr = load_land_registry(lr_paths)
    matched, funnel = match(lr, load_epc(epc_path))
    return clean(matched, funnel)


if __name__ == "__main__":  # pragma: no cover
    raw = Path(__file__).resolve().parents[1] / "data" / "raw"
    df, f = build(sorted(raw.glob("ppd_*.csv")), next(raw.glob("epc_*.csv")))
    print(f, len(df))
