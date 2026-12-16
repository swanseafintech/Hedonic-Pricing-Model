# Hedonic Pricing Model

A hedonic regression of London flat prices, built by the Swansea FinTech Society. It estimates what size, floor level, building age, new-build status, location and timing are each worth, from 1,935 public flat sales in Hammersmith (W6) and West Kensington (W14). It then uses those estimates to value all 137 flats planned at 255 Hammersmith Road, W6.

Everything runs twice and agrees to within a penny per unit: in **Python** (`hedonic/`, with robust standard errors and cross-validation) and in **Excel** (`models/hedonic_pricing_model.xlsx`, where `LINEST` re-estimates every coefficient live from the sales sheet).

## Headline results

| | Value |
|---|---|
| Size elasticity | **0.93** (SE 0.013). A 10% larger flat sells for about 9.3% more |
| Built 2007 or later | **+31%** against 1930 to 2006 stock, same size and location |
| Ground floor | **−6.5%** against a mid floor |
| Location | W14 8 sells **25%** above W6 7, the scheme's sector |
| Fit | R² 0.81 on 1,935 sales; out-of-sample median error 13% |
| Scheme GDV, base case | **£91.6m** (137 flats, 90,944 sq ft, £1,008 psf) |
| Scheme GDV, downside | **£82.5m** with a 10% office-conversion discount |

![Estimated premiums](outputs/chart_premiums.png)

## What a hedonic model is

A flat is a bundle of characteristics: size, floor, age of the building, location. A hedonic model (Rosen, 1974) regresses sale prices on those characteristics to recover the implicit price of each one. The specification here is semi-log:

```
ln(price) = a + b·ln(size) + c·new_build + floor band + build era + postcode sector + sale year + e
```

- `b` is an elasticity: the % change in price for a 1% change in size.
- Every other term is a premium against a base category (mid floor, built 1930 to 2006, W6 7, sold in 2022). `exp(coef) − 1` turns it into a percentage.
- The sale-year terms absorb market movement, so time is not confused with the other effects.

## Data

Two free government datasets, joined by address:

1. **HM Land Registry Price Paid Data:** every standard flat sale in W6 and W14 from January 2022 to October 2026, with price and date.
2. **MHCLG energy performance certificates (EPCs):** floor area, floor level and construction age for every flat with a certificate in Hammersmith & Fulham and Kensington & Chelsea.

| Step | Sales |
|---|---|
| Standard flat sales in the two boroughs | 3,000 |
| Matched to an EPC by address | 2,154 (72%) |
| Less several-flats-in-one-transaction sales, extreme £psf and sizes | −64 |
| Less non-round prices (shared ownership and other part-sales) | −155 |
| **Used in the model** | **1,935** |

The non-round-price filter matters. 125 of the 339 new-build sales had prices like £244,604: shared-ownership share sales at a median £623 psf, against £1,155 psf for genuine new-build sales. Left in, they flip the new-build effect from +4.8% to −4.9% and cut the combined premium for a new flat in a post-2007 block from +37% to +19%.

The published dataset (`data/comps_w6_w14.csv`) is de-identified: postcode sector, sale month, price, size, floor band, era and new-build flag only. The EPC licence restricts reuse of its address fields, so no addresses, full postcodes or sale IDs are published. `scripts/build_dataset.py` rebuilds it from your own downloads; see `data/README.md`.

## Valuing 255 Hammersmith Road

The scheme converts L'Oréal's former UK headquarters, on the corner of Hammersmith Road and Butterwick, into 137 flats: 13 one-bed one-person, 103 one-bed two-person and 21 two-bed three-person homes (Hammersmith Today, 2025). Each flat is priced as a new build in a post-2007 building in W6 7, at 2026 prices, using its own size and floor band.

| Case | GDV | vs base |
|---|---|---|
| **Base case** | **£91.6m** | |
| Coefficient uncertainty, 80% range | £88.2m to £95.1m | ±3.8% |
| Sector W6 8 instead of W6 7 | £89.1m | −2.7% |
| Remove the model's new-build overprice (cross-validation) | £86.7m | −5.3% |
| Office-conversion discount −5% | £87.0m | −5.0% |
| **Office-conversion discount −10% (downside)** | **£82.5m** | −10.0% |
| 2025 price level | £95.9m | +4.6% |
| Cross-check: 2026 asking-price anchor (£1,130 psf) | £100.3m | +9.4% |

| Class | Units | Avg size | Avg price | Avg £psf |
|---|---|---|---|---|
| 1B1P | 13 | 628 sq ft | £621k | £989 |
| 1B2P | 103 | 654 sq ft | £660k | £1,010 |
| 2B3P | 21 | 736 sq ft | £740k | £1,006 |

The asking-price cross-check lands 9% above the model, which fits the usual gap between asking and achieved prices.

## Validation

| Test (10-fold cross-validation, each sale predicted by a model that never saw it) | Result |
|---|---|
| Mean absolute error, hedonic model | 17.8% |
| Mean absolute error, sector median £psf × size | 20.0% |
| Median absolute error, hedonic model | 13.0% |
| New builds in post-2007 blocks (n = 195): mean error | +5.3% (model prices them slightly high) |

![Out-of-sample predictions](outputs/chart_cv.png)

Diagnostics: residual variance is not constant (Breusch-Pagan p < 0.001), so inference uses heteroskedasticity-robust (HC1) standard errors (MacKinnon & White, 1985). Residuals are fat-tailed, so p-values are approximate. Largest VIF is 3.4, so collinearity is not a concern. Prices are converted back from logs with Duan's (1983) smearing factor.

## Limitations

- **Conversion vs purpose-built.** The scheme is an office conversion. The data cannot separate conversions from purpose-built new blocks, so any conversion discount is a judgement, tested at −5% and −10%.
- **Single units are rough.** Median error is 13% per flat. Scheme totals are steadier because errors partly cancel.
- **Floor is a band.** New-build EPCs record "ground / mid / top" rather than the storey, so a per-storey premium cannot be estimated. In this sample, mid floors are worth about the same at any height.
- **Top floor.** The −4.8% top-floor effect comes mostly from period walk-up conversions. It may not apply to the scheme's eighth floor, which has a lift.
- **Match rate.** 28% of sales could not be matched to a certificate. If they differ systematically, the estimates could be biased.
- **Postcode sector.** W6 7 is inferred from neighbouring Hammersmith Road addresses; W6 8 is tested above.

## Earlier versions

v1 and v2.1 were hand-calibrated factor models, not regressions: one base price per unit class, so price ignored size, and an 8% per-floor premium taken from one pair of sales. An interim version estimated a regression on 52 comparables from a single North London block. It was replaced because those comparables came from licensed data that cannot be republished, and because a W6/W14 sample estimates the local price level directly instead of borrowing it from an asking price.

The unit schedule's own class column also disagrees with the plan types for five units (102, 109, 204, 304, 404). The plan types match the planning application, so the model uses them.

## Repository

```
data/       comps_w6_w14.csv (model data) · scheme_255_hammersmith_road_units.csv · README.md
            raw/ is where your own downloads go (not published)
hedonic/    matching.py (Land Registry to EPC join, cleaning) · data.py · model.py · pricing.py
scripts/    build_dataset.py · run_model.py · build_workbook.py
models/     hedonic_pricing_model.xlsx (live LINEST model)
outputs/    coefficients, cross-validation errors, unit prices, sensitivity, summary.json, charts
tests/      pytest suite, including recovery of known effects from synthetic data
```

```bash
pip install -r requirements.txt
python scripts/run_model.py        # estimate, validate, price the scheme, draw charts
python scripts/build_workbook.py   # write the Excel model
pytest
# optional, needs your own downloads in data/raw/:
python scripts/build_dataset.py
```

In the workbook, edit only blue cells on **Inputs**. Yellow cells are the key assumptions.

## Data licences

Contains HM Land Registry data © Crown copyright and database right 2026. This data is licensed under the Open Government Licence v3.0.

Contains energy performance certificate data from the Ministry of Housing, Communities and Local Government, licensed under the Open Government Licence v3.0 (non-address fields). Address fields were used only to join the two datasets and are not published.

## References

Duan, N. (1983). Smearing estimate: A nonparametric retransformation method. *Journal of the American Statistical Association, 78*(383), 605–610. https://doi.org/10.1080/01621459.1983.10478017

Hammersmith Today. (2025, September 13). *New bid to convert former L'Oreal HQ into flats*. https://static.hammersmithtoday.co.uk/page/hammersmithtoday/info/ldrsplanning013loreal.htm

HM Land Registry. (2026). *Price paid data* [Data set]. https://landregistry.data.gov.uk/app/ppd

MacKinnon, J. G., & White, H. (1985). Some heteroskedasticity-consistent covariance matrix estimators with improved finite sample properties. *Journal of Econometrics, 29*(3), 305–325. https://doi.org/10.1016/0304-4076(85)90158-7

Ministry of Housing, Communities and Local Government. (2026). *Energy performance of buildings data: Domestic certificates* [Data set]. https://get-energy-performance-data.communities.gov.uk/

PrimeLocation. (2026, April 22). *1 bed flat for sale, London W6* [Property listing]. https://www.primelocation.com/new-homes/details/73002683/

Rosen, S. (1974). Hedonic prices and implicit markets: Product differentiation in pure competition. *Journal of Political Economy, 82*(1), 34–55. https://doi.org/10.1086/260169

Savills. (2026). *Artisi, 181 King Street, Hammersmith, London, W6 9JU* [New homes listing]. https://search.savills.com/property-detail/gblhrdcid220003
