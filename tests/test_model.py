from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import hedonic as hp
from hedonic.data import add_variables
from hedonic.matching import id_tokens, name_tokens

ROOT = Path(__file__).resolve().parents[1]


def synthetic(n=3000, seed=0):
    """Sales generated from known effects, to check the model recovers them."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({
        "size_sqft": rng.uniform(350, 1400, n),
        "floor_band": rng.choice(["basement", "ground", "mid", "top"], n),
        "era": rng.choice(["pre1930", "1930to2006", "2007plus"], n),
        "sector": rng.choice(["W6 0", "W6 7", "W6 8", "W6 9", "W14 0", "W14 8", "W14 9"], n),
        "year": rng.choice([2022, 2023, 2024, 2025, 2026], n),
        "new_build": rng.integers(0, 2, n),
    })
    ln_p = (7.0 + 0.9 * np.log(df.size_sqft) + 0.05 * df.new_build
            - 0.07 * (df.floor_band == "ground") + 0.25 * (df.era == "2007plus")
            + 0.20 * (df.sector == "W14 8") - 0.04 * (df.year == 2026) + rng.normal(0, 0.05, n))
    df["price_gbp"] = np.exp(ln_p)
    return add_variables(df)


def test_recovers_known_effects():
    m = hp.fit(synthetic(), diagnostics=False)
    assert m.params["ln_size"] == pytest.approx(0.9, abs=0.01)
    assert m.params["floor_band_ground"] == pytest.approx(-0.07, abs=0.01)
    assert m.params["era_2007plus"] == pytest.approx(0.25, abs=0.01)
    assert m.params["sector_W148"] == pytest.approx(0.20, abs=0.01)
    assert m.params["floor_band_top"] == pytest.approx(0.0, abs=0.01)


def test_address_tokens_match_land_registry_to_epc_style():
    lr = id_tokens("FLAT 10 95 SINCLAIR ROAD")
    epc = id_tokens("Flat 10 95 Sinclair Road")
    assert lr == epc == frozenset({"10", "95"})
    assert id_tokens("FLAT 1 31") != id_tokens("FLAT 11 31")
    assert name_tokens("APARTMENT 52 GLENBROOK APARTMENTS") <= name_tokens("Apartment 52, Glenbrook Apartments")


def test_published_dataset_is_deidentified_and_complete():
    df = pd.read_csv(ROOT / "data" / "comps_w6_w14.csv")
    assert len(df) == 1935
    assert set(df.columns) == {"sector", "sale_month", "price_gbp", "size_sqft", "floor_band", "era", "new_build"}
    assert df.sector.str.fullmatch(r"W(6|14) \d").all()  # sector only, never a full postcode
    assert (df.price_gbp % 50 == 0).all()


def test_scheme_prices_are_sane():
    comps = hp.load_comps(ROOT / "data" / "comps_w6_w14.csv")
    m = hp.fit(comps, diagnostics=False)
    scheme = hp.load_scheme(ROOT / "data" / "scheme_255_hammersmith_road_units.csv")
    out = hp.price_units(scheme, m, hp.Assumptions())
    assert len(out) == 137 and (out.price_gbp > 0).all()
    mid = out[out.floor_band == "mid"].sort_values("size_sqft")
    assert mid.price_gbp.is_monotonic_increasing  # bigger flat, same band: higher price
    assert 700 < out.price_gbp.sum() / out.area_sqft.sum() < 1500  # blended £psf in a plausible W6 range
