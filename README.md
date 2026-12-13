# Hedonic Pricing Model

A hedonic regression for pricing new-build flats, built by the Swansea FinTech Society. It estimates how sale prices respond to size, floor level and time from real comparable sales, then uses those estimates to price every unit in a 137-flat scheme on Hammersmith Road, London.

Everything runs twice and agrees to the penny: in **Python** (`hedonic/`, with robust standard errors and validation) and in **Excel** (`models/hedonic_pricing_model.xlsx`, where `LINEST` re-estimates the coefficients live from the comps sheet).

## Headline results

| | Value |
|---|---|
| Size elasticity | **0.82** (SE 0.04). A 10% larger flat sells for about 8.1% more, so £psf falls as size rises |
| Floor premium | **+0.77% per storey** (SE 0.15pp) |
| Fit | R² 0.94 on 52 sales; leave-one-out error 4.2% vs 5.2% for the average-£psf shortcut |
| Scheme GDV, base case | **£100.9m** (137 units, 90,944 sq ft, £1,110 psf blended) |
| GDV range, anchor ±10% | £90.8m to £111.0m |

The anchor (the scheme's local £psf benchmark) moves GDV ten times more than any estimated coefficient. That is where further evidence is worth most.

## What a hedonic model is

A flat is a bundle of characteristics: floor area, height in the building, outdoor space, aspect, location. A hedonic model (Rosen, 1974) regresses sale prices on those characteristics to recover the implicit price of each one. Here the specification is semi-log with time dummies:

```
ln(price) = a + b_size · ln(size) + b_floor · storey + d_2020 + d_2021 + d_2022 + e
```

- `b_size` is an elasticity: the % change in price for a 1% change in size.
- `exp(b_floor) − 1` is the % premium per storey.
- The period dummies absorb market movement between 2019 and 2023, so the size and floor effects are not confused with time.

## Why the previous version was replaced

The earlier workbook (kept in `archive/v2.1/`) was a hand-calibrated factor model, not a regression. Its main faults:

1. **Price ignored size.** Each class had one base price, so a 637 sq ft "1B1P" was £380k while an identical 637 sq ft "1B2P" was £1.056m. Size is the strongest driver of flat prices.
2. **One-beds priced off a two-bed.** The 1B2P units (one-bedroom flats) used a £900k base taken from a 1,033 sq ft Brook Green two-bed, giving about £1,850 psf. Current W6 new-build asking prices run nearer £1,100 to £1,150 psf.
3. **Floor premium 10x too high.** 8% per floor came from one pair of sales. The regression estimates 0.77%. With 8% per floor the scheme's GDV rises by 14% on that alone (see Sensitivity).
4. **Single-sale parameters.** The −45% ground-floor penalty and £7,000/sqm balcony rate each came from one or two observations, with no measure of error.
5. **Class labels disagree with plan types.** Plan-type prefixes (0, 1, 2) give 13 / 103 / 21 units; the class column gives 16 / 100 / 21. Five units are probably mislabelled. The hedonic model prices on size and floor, so this no longer changes any price, but it should be checked against the drawings.

## Method

1. **Comps.** 52 resales from one comparable block in North London, December 2018 to March 2023, each with floor area, storey, bedrooms and sale month (`data/comps_north_london_resales.csv`).
2. **Estimation.** OLS on the specification above. Classic and heteroskedasticity-robust (HC1) standard errors are reported. Bedrooms were tested and add nothing once size is in the model (p > 0.1), so they are excluded.
3. **Re-basing to the scheme's market.** The comps sit in a cheaper market, so their price level (the intercept) does not transfer. Their slopes do. Each unit is priced relative to one evidenced reference unit:

   ```
   P_i = Anchor_psf · S_ref · (S_i / S_ref)^b_size · exp(b_floor · (storey_i − storey_ref))
         · (1 + aspect_i) · (1 + level_adj) + balcony_i
   ```

   Base anchor: **£1,130 psf for a 562 sq ft one-bed**, from 2026 W6 new-build asking evidence: a 562 sq ft one-bed listed at £635,000 (£1,129 psf) and Artisi on King Street, W6, at £600,000 to £925,000 for 538 to 803 sq ft (£1,115 to £1,152 psf).
4. **Assumptions kept apart from estimates.** Aspect premiums, balcony value and the level adjustment default to zero and sit on the Inputs sheet with notes. The comps do not record those attributes, so the model does not pretend to estimate them.

## Validation

| Test | Hedonic | Average £psf × size |
|---|---|---|
| Leave-one-out, comp block (n = 52) | 4.2% MAPE | 5.2% MAPE |
| Out-of-market, SE10 flats, slopes kept and level refitted (n = 12) | 10.6% MAPE | 10.9% MAPE |

The out-of-market test mirrors how the model prices Hammersmith. On SE10 sales from many different buildings, both methods err by about 11%: building quality dominates there. The test does not contradict the transferred slopes, but with 12 sales it is weak evidence for them.

Diagnostics: no heteroskedasticity (Breusch-Pagan p = 0.53), no collinearity (max VIF 1.4). Residuals are fat-tailed (Jarque-Bera p < 0.001), driven mainly by one cheap 14th-floor three-bed; dropping it moves the size elasticity from 0.82 to 0.85, inside two standard errors.

![£psf against size](outputs/chart_psf_vs_size.png)
![Leave-one-out predictions](outputs/chart_loocv.png)

## Limitations

- **Transfer assumption.** The comps are resales in one North London block; the scheme is new-build in W6/W14. The model assumes size and floor effects carry across London flats. Plausible, not proven.
- **Anchor is an asking price.** Achieved prices usually sit below asking. `LevelAdj` handles this; Sensitivity shows −5% costs £5.0m of GDV.
- **Unpriced attributes.** Aspect, outdoor space, views, specification and service charges are not in the comp data.
- **Small sample.** 52 sales from one building. The next step is a W6/W14 comp set with floor areas (Land Registry prices joined to EPC floor areas), which would let the model estimate the level directly instead of borrowing it.

## Repository

```
data/       comps, validation sales and the unit schedule (see data/README.md)
hedonic/    Python package: data.py (cleaning), model.py (regression, validation), pricing.py
scripts/    run_model.py (estimate, validate, price, chart) · build_workbook.py (Excel)
models/     hedonic_pricing_model.xlsx: live LINEST model
outputs/    coefficients, unit prices, sensitivity, summary.json, charts
tests/      pytest suite, including recovery of known coefficients from synthetic data
archive/    the replaced v2.1 factor model and report
```

```bash
pip install -r requirements.txt
python scripts/run_model.py        # writes outputs/
python scripts/build_workbook.py   # writes models/hedonic_pricing_model.xlsx
pytest
```

In the workbook, edit only blue cells on **Inputs**. Yellow cells are the key assumptions.

## References

Duan, N. (1983). Smearing estimate: A nonparametric retransformation method. *Journal of the American Statistical Association, 78*(383), 605–610. https://doi.org/10.1080/01621459.1983.10478017

MacKinnon, J. G., & White, H. (1985). Some heteroskedasticity-consistent covariance matrix estimators with improved finite sample properties. *Journal of Econometrics, 29*(3), 305–325. https://doi.org/10.1016/0304-4076(85)90158-7

PrimeLocation. (2026, April 22). *1 bed flat for sale, London W6* [Property listing]. https://www.primelocation.com/new-homes/details/73002683/

Rosen, S. (1974). Hedonic prices and implicit markets: Product differentiation in pure competition. *Journal of Political Economy, 82*(1), 34–55. https://doi.org/10.1086/260169

Savills. (2026). *Artisi, 181 King Street, Hammersmith, London, W6 9JU* [New homes listing]. https://search.savills.com/property-detail/gblhrdcid220003
