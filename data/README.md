# Data

## comps_w6_w14.csv (model data)

1,935 open-market flat sales in W6 and W14, January 2022 to October 2026. One row per sale. De-identified: no addresses, full postcodes or sale IDs.

| Column | Meaning | Source |
|---|---|---|
| sector | Postcode sector, e.g. `W6 7` | Land Registry |
| sale_month | Month of completion, `YYYY-MM` | Land Registry |
| price_gbp | Sale price, £ | Land Registry |
| size_sqft | Total floor area, sq ft (EPC square metres × 10.7639) | EPC |
| floor_band | `basement`, `ground`, `mid` or `top` | EPC |
| era | Build era: `pre1930`, `1930to2006` or `2007plus` | EPC |
| new_build | 1 if Land Registry records the sale as a new build | Land Registry |

### How it was built (`hedonic/matching.py`)

1. **Sales:** Land Registry standard-price sales (category A) of flats and maisonettes in W6 and W14, in Hammersmith & Fulham or Kensington & Chelsea: 3,000 sales. The 27 Hounslow sales are excluded.
2. **Match:** each sale is matched to a certificate in the same postcode with the same flat and house numbers and, where the sale names a building, the same building name. If candidate certificates for different properties disagree on floor area by more than 10%, the sale is dropped as ambiguous. The latest certificate lodged up to 90 days after the sale is used. 2,154 sales matched (72%).
3. **Clean:**
   - Drop sales sharing a price, date and postcode (several flats sold together): 15.
   - Drop £psf outside the 1st to 99th percentile (£342 to £1,798): 44.
   - Drop floor areas outside 20 to 250 sqm: 12. Some sales fail more than one of these three filters, so together they remove 64.
   - Drop non-round prices (not a multiple of £50). These are almost all shared-ownership or other part-sales: 155.
4. **Floor band:** exact floors map to basement (−1), ground (0) or mid. A flat is `top` if the certificate flags it as the top storey or records "top floor". New-build certificates record only ground / mid / top.
5. **Era:** EPC age bands, or a bare year on new-build certificates, map to the three eras.

The full count at each step is in `build_funnel.json`.

### Rebuild it yourself

`data/raw/` is not published. To rebuild the dataset:

1. **Land Registry:** in the Price Paid Data report builder (landregistry.data.gov.uk/app/ppd), choose postcode `W6`, property type Flats/Maisonettes and dates from 2022-01-01. Download as CSV to `data/raw/ppd_W6.csv`. Repeat for `W14` as `ppd_W14.csv`.
2. **EPC:** sign in at get-energy-performance-data.communities.gov.uk (free account). Download domestic certificates for Hammersmith and Fulham plus Kensington and Chelsea, from 2012 onwards, to `data/raw/epc_*.csv`.
3. Run `python scripts/build_dataset.py`.

Later downloads will contain more sales, so the counts will change.

## scheme_255_hammersmith_road_units.csv (the scheme)

137 units on floors 1 to 8 of the proposed conversion of 255 Hammersmith Road, from the public planning documents and the developer's published information.

| Column | Meaning |
|---|---|
| floor, unit | Floor number (1 = ground) and unit number |
| plan_type | Plan reference. Prefix 0 / 1 / 2 = 1B1P / 1B2P / 2B3P |
| unit_class | Class from the plan type (13 / 103 / 21, matching the planning application) |
| unit_class_schedule | The schedule's own class column, which disagrees for units 102, 109, 204, 304 and 404 |
| aspect | Main aspect (not used by the model) |
| area_sqft, area_sqm | Floor area |
| v1_flat_price_gbp | Price from the first, non-regression version, kept for comparison |

## Licences

Contains HM Land Registry data © Crown copyright and database right 2026. This data is licensed under the Open Government Licence v3.0.

EPC non-address fields are licensed under the Open Government Licence v3.0. EPC address fields are © Ordnance Survey and Royal Mail and may only be used for purposes connected with energy performance. Here they are used only to join the two datasets and are not published.
