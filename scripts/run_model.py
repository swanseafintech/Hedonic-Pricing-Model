"""Estimate the model, test it, price the scheme and write everything to outputs/.

Run from the repository root:  python scripts/run_model.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import hedonic as hp  # noqa: E402

DATA, OUT = ROOT / "data", ROOT / "outputs"
BLUE, INK, MUTED, GRID = "#257de0", "#191919", "#666666", "#eeeeee"


def main() -> dict:
    OUT.mkdir(exist_ok=True)
    comps = hp.load_comps(DATA / "comps_w6_w14.csv")
    m = hp.fit(comps)
    m.coefficient_table().to_csv(OUT / "coefficients.csv", float_format="%.6f")

    cv = hp.cross_validate(comps)
    cv.to_csv(OUT / "cv_errors.csv", index=False, float_format="%.5f")
    nb_modern = (cv.new_build == 1) & (cv.era == "2007plus")
    nb_bias = float(cv.err_hedonic[nb_modern].mean())

    scheme = hp.load_scheme(DATA / "scheme_255_hammersmith_road_units.csv")
    a = hp.Assumptions()
    priced = hp.price_units(scheme, m, a)
    priced.to_csv(OUT / "unit_prices.csv", index=False, float_format="%.2f")
    sens = hp.sensitivity(scheme, m, a, nb_bias)
    sens.to_csv(OUT / "sensitivity.csv", index=False, float_format="%.4f")

    g = priced.groupby("unit_class")
    by_class = g.agg(units=("unit", "count"), avg_sqft=("area_sqft", "mean"), min_price=("price_gbp", "min"),
                     avg_price=("price_gbp", "mean"), max_price=("price_gbp", "max"), gdv=("price_gbp", "sum"))
    by_class["avg_psf"] = by_class.gdv / g.area_sqft.sum()
    by_class.to_csv(OUT / "summary_by_class.csv", float_format="%.0f")

    funnel = json.loads((DATA / "build_funnel.json").read_text())
    summary = {
        "n": m.n, "r2": m.r2, "adj_r2": m.adj_r2, "sigma_log": m.sigma, "smear": m.smear,
        "size_elasticity": float(m.params["ln_size"]), "size_elasticity_se": float(m.se_robust["ln_size"]),
        "premiums_pct": {k: float(np.exp(v) - 1) for k, v in m.params.items() if k not in ("const", "ln_size")},
        "cv_mape_hedonic": float(cv.err_hedonic.abs().mean()),
        "cv_median_abs_err_hedonic": float(cv.err_hedonic.abs().median()),
        "cv_mape_sector_psf": float(cv.err_sector_psf.abs().mean()),
        "cv_new_build_2007plus": {"n": int(nb_modern.sum()), "mean_error": nb_bias,
                                  "mape": float(cv.err_hedonic[nb_modern].abs().mean())},
        "diagnostics": m.diagnostics,
        "gdv_gbp": float(priced.price_gbp.sum()),
        "gdv_80pct_coefficient_range": hp.gdv_interval(scheme, m, a),
        "blended_psf": float(priced.price_gbp.sum() / priced.area_sqft.sum()),
        "gdv_v1_flat_prices_gbp": float(scheme.v1_flat_price_gbp.sum()),
        "data_funnel": funnel,
        "assumptions": a.__dict__,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    _charts(m, comps, cv)
    return summary


def _style(ax, grid_axis="y"):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#cccccc")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _charts(m, comps, cv):
    plt.rcParams["font.family"] = "DejaVu Sans"

    # 1. Estimated premiums with 95% intervals (robust SE), grouped by factor.
    rows = [
        ("New build (vs resale)", "new_build"),
        ("Built 2007 or later (vs 1930-2006)", "era_2007plus"),
        ("Built before 1930 (vs 1930-2006)", "era_pre1930"),
        ("Basement (vs mid floor)", "floor_band_basement"),
        ("Ground floor (vs mid floor)", "floor_band_ground"),
        ("Top floor (vs mid floor)", "floor_band_top"),
        ("W14 8 (vs W6 7)", "sector_W148"),
        ("W14 0 (vs W6 7)", "sector_W140"),
        ("W14 9 (vs W6 7)", "sector_W149"),
        ("W6 9 (vs W6 7)", "sector_W69"),
        ("W6 0 (vs W6 7)", "sector_W60"),
        ("W6 8 (vs W6 7)", "sector_W68"),
    ]
    labels = [r[0] for r in rows][::-1]
    b = np.array([m.params[k] for _, k in rows])[::-1]
    se = np.array([m.se_robust[k] for _, k in rows])[::-1]
    pct, lo, hi = np.exp(b) - 1, np.exp(b - 1.96 * se) - 1, np.exp(b + 1.96 * se) - 1
    fig, ax = plt.subplots(figsize=(7.5, 5.2), dpi=150)
    _style(ax, "x")
    y = np.arange(len(labels))
    ax.barh(y, pct, height=0.55, color=BLUE, zorder=3)
    ax.errorbar(pct, y, xerr=[pct - lo, hi - pct], fmt="none", ecolor=INK, elinewidth=1, capsize=2.5, zorder=4)
    ax.axvline(0, color="#999999", linewidth=1)
    for yi, v, h in zip(y, pct, hi):
        ax.text(max(h, 0) + 0.008, yi, f"{v:+.1%}", va="center", fontsize=8, color=INK)
    ax.set_yticks(y, labels, fontsize=8.5)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.set_xlim(min(lo.min(), 0) - 0.03, hi.max() + 0.09)
    ax.set_title("Price premiums, same size and sale year (95% intervals)", color=INK, fontsize=11, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "chart_premiums.png")
    plt.close(fig)

    # 2. Out-of-sample predictions against actual prices.
    actual = cv.price_gbp
    pred = actual * (1 + cv.err_hedonic)
    fig, ax = plt.subplots(figsize=(5.4, 5.2), dpi=150)
    _style(ax, "both")
    lo_, hi_ = 1.5e5, 4e6
    ax.plot([lo_, hi_], [lo_, hi_], color="#bbbbbb", linewidth=1, zorder=1)
    ax.scatter(actual, pred, s=9, color=BLUE, alpha=0.45, linewidth=0, zorder=3)
    ax.set_xscale("log"), ax.set_yscale("log")
    ax.set_xlim(lo_, hi_), ax.set_ylim(lo_, hi_)
    ticks = [2e5, 5e5, 1e6, 2e6, 4e6]
    fmt = matplotlib.ticker.FuncFormatter(lambda x, _: f"£{x/1e6:.2g}m" if x >= 1e6 else f"£{x/1e3:.0f}k")
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_locator(matplotlib.ticker.FixedLocator(ticks))
        axis.set_minor_locator(matplotlib.ticker.NullLocator())
        axis.set_major_formatter(fmt)
    ax.set_xlabel("Actual sale price", color=MUTED, fontsize=9)
    ax.set_ylabel("Predicted, sale held out (10-fold)", color=MUTED, fontsize=9)
    ax.set_title(f"Out-of-sample: median error {cv.err_hedonic.abs().median():.1%}, n = {len(cv):,}",
                 color=INK, fontsize=11, loc="left")
    fig.tight_layout()
    fig.savefig(OUT / "chart_cv.png")
    plt.close(fig)


if __name__ == "__main__":
    s = main()
    print(json.dumps({k: v for k, v in s.items() if k not in ("premiums_pct", "assumptions")}, indent=2))
