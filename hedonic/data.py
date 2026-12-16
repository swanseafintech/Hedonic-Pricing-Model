"""Load the model dataset and the scheme's unit schedule, and add regression variables."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

# Reference (omitted) category of each factor. Every coefficient reads "versus this".
BASE = {"floor_band": "mid", "era": "1930to2006", "sector": "W6 7", "year": 2022}
LEVELS = {
    "floor_band": ["basement", "ground", "top"],
    "era": ["2007plus", "pre1930"],
    "sector": ["W14 0", "W14 8", "W14 9", "W6 0", "W6 8", "W6 9"],
    "year": [2023, 2024, 2025, 2026],
}


def dummy_name(factor: str, level) -> str:
    return f"{factor}_{str(level).replace(' ', '')}"


REGRESSORS = ["ln_size", "new_build"] + [dummy_name(f, l) for f, ls in LEVELS.items() for l in ls]


def add_variables(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["ln_size"] = np.log(out["size_sqft"])
    if "price_gbp" in out:
        out["ln_price"] = np.log(out["price_gbp"])
        out["psf"] = out["price_gbp"] / out["size_sqft"]
    for f, ls in LEVELS.items():
        for l in ls:
            out[dummy_name(f, l)] = (out[f] == l).astype(int)
    return out


def load_comps(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["year"] = df["sale_month"].str[:4].astype(int)
    return add_variables(df)


def load_scheme(path: str | Path, ground_floor_label: int = 1) -> pd.DataFrame:
    """Unit schedule. Floor `ground_floor_label` is ground; the highest floor is 'top'."""
    df = pd.read_csv(path)
    df["floor_band"] = np.where(df["floor"] == ground_floor_label, "ground",
                                np.where(df["floor"] == df["floor"].max(), "top", "mid"))
    df["size_sqft"] = df["area_sqft"]
    return df
