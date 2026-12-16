"""Price the scheme's units with the fitted model.

Each unit gets the model's predicted price for a flat of its size and floor band,
in the scheme's postcode sector, build era and sale year, as a new build:

    P_i = exp(a + b*ln(size_i) + band_i + c*new_build + era + sector + year) * smear * (1 + level_adj)

level_adj is the only judgement: for example a discount because the scheme is an
office conversion rather than a purpose-built block. It is zero in the base case.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from .data import add_variables
from .model import HedonicFit, design


@dataclass(frozen=True)
class Assumptions:
    sector: str = "W6 7"
    era: str = "2007plus"
    new_build: int = 1
    year: int = 2026
    level_adj: float = 0.0
    # cross-check only: the earlier asking-price anchor
    anchor_psf: float = 1130.0
    anchor_size_sqft: float = 562.0


def _frame(scheme: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    f = scheme[["size_sqft", "floor_band"]].copy()
    f["sector"], f["era"], f["new_build"], f["year"] = a.sector, a.era, a.new_build, a.year
    return add_variables(f)


def price_units(scheme: pd.DataFrame, m: HedonicFit, a: Assumptions, params: pd.Series | None = None) -> pd.DataFrame:
    p = m.params if params is None else params
    out = scheme.copy()
    out["price_gbp"] = np.exp(design(_frame(scheme, a)) @ p).values * m.smear * (1 + a.level_adj)
    out["psf"] = out.price_gbp / out.size_sqft
    lo, hi = np.exp(np.array([-1, 1]) * 1.2816 * m.sigma)
    out["band80_low"], out["band80_high"] = out.price_gbp * lo, out.price_gbp * hi
    return out


def gdv(scheme, m, a, params=None) -> float:
    return float(price_units(scheme, m, a, params)["price_gbp"].sum())


def anchor_gdv(scheme: pd.DataFrame, m: HedonicFit, a: Assumptions) -> float:
    """Earlier method: an asking-price benchmark for a mid-floor reference flat,
    scaled to each unit by the estimated size elasticity and floor-band effects."""
    b = m.params
    band = scheme.floor_band.map(lambda x: b.get(f"floor_band_{x}", 0.0))
    return float((a.anchor_psf * a.anchor_size_sqft
                  * (scheme.size_sqft / a.anchor_size_sqft) ** b["ln_size"] * np.exp(band)).sum())


def gdv_interval(scheme, m, a, level=0.8, draws=5000, seed=0) -> tuple[float, float]:
    """Range of GDV from uncertainty in the coefficients alone (robust covariance)."""
    X = design(_frame(scheme, a)).values
    sims = np.random.default_rng(seed).multivariate_normal(m.params.values, m.cov_robust.values, draws)
    g = (np.exp(X @ sims.T) * m.smear * (1 + a.level_adj)).sum(axis=0)
    q = (1 - level) / 2
    return float(np.quantile(g, q)), float(np.quantile(g, 1 - q))


def sensitivity(scheme, m: HedonicFit, a: Assumptions, new_build_bias: float) -> pd.DataFrame:
    """One judgement moved at a time. Coefficient uncertainty is shown as a joint 80%
    range: moving one coefficient alone ignores that the intercept moves with it."""
    lo, hi = gdv_interval(scheme, m, a)
    cases = [
        ("Base case", gdv(scheme, m, a)),
        ("Coefficient uncertainty, 80% range: low", lo),
        ("Coefficient uncertainty, 80% range: high", hi),
        ("Sector W6 8 instead of W6 7", gdv(scheme, m, replace(a, sector="W6 8"))),
        ("Remove model's new-build overprice in cross-validation",
         gdv(scheme, m, replace(a, level_adj=a.level_adj - new_build_bias))),
        ("Office-conversion discount -5%", gdv(scheme, m, replace(a, level_adj=a.level_adj - 0.05))),
        ("Office-conversion discount -10%", gdv(scheme, m, replace(a, level_adj=a.level_adj - 0.10))),
        ("2025 price level", gdv(scheme, m, replace(a, year=2025))),
        ("Cross-check: asking-price anchor £1,130 psf", anchor_gdv(scheme, m, a)),
    ]
    out = pd.DataFrame(cases, columns=["scenario", "gdv_gbp"])
    out["vs_base"] = out.gdv_gbp / out.gdv_gbp.iloc[0] - 1
    return out
