# Data Quality Log

Every issue found in the raw files, what was done about it, and why. Documenting this is part of the deliverable:
it shows the analysis can be trusted.

| # | Issue | Evidence | Decision |
|---|-------|----------|----------|
| 1 | **`return_transaction_1998.csv` uses DD/MM/YYYY**; every other file uses MM/DD/YYYY | In the 1998 returns file the *first* number goes up to 30 and the *second* never exceeds 12 (e.g. `13/01/1998`). In the 1997 file it is the reverse | Parsed each file with its own format. A script assertion checks that all 1997 returns fall in 1997 and all 1998 returns in 1998. Left unfixed, Power BI would silently turn `02/01/1998` into 1 Feb instead of 2 Jan, and raise errors on every date whose day is greater than 12 |
| 2 | Leading zeros are inconsistent (`01/02/1997` vs `1/13/1997`) | calendar and return files | Harmless once parsed. All dates are exported as ISO `YYYY-MM-DD` so Power BI never guesses from the PC's regional settings |
| 3 | **Only 13 of 24 stores have 1997 sales**; all 24 have 1998 sales | Stores 1, 4, 5, 8, 9, 10, 12, 18, 19, 20, 21 have no 1997 rows | Headline YoY growth (+112 %) is a data-coverage effect, not growth. Added `dim_store[data_cohort]` so "like-for-like" (13 stores) can be isolated: real growth is **+8.4 %** |
| 4 | **Stores 2, 5, 14, 22 (all Small Grocery) have sales but zero return records** | Return table has 20 distinct stores | Kept the stores. Added `has_return_data` and a "reporting stores" return-rate measure (1.01 % vs 0.99 %). Flagged as a data-capture gap to confirm with the business |
| 5 | **Returns have no `customer_id`** | Column list of the return files | Return analysis is possible by date / store / product only. Customer slicers will not filter return measures. Called out on the dashboard |
| 6 | No revenue, cost or return-value column | Sales rows only have quantity | Revenue = quantity x `product_retail_price`; Cost = quantity x `product_cost`; Return value = quantity x retail price (assumes a full-price refund) |
| 7 | 9 exact duplicate sales rows, 5 exact duplicate return rows | `DataFrame.duplicated()` | **Kept.** There is no transaction ID, so two identical lines can be two genuine purchases. Impact < 0.1 % |
| 8 | Region typo: `Marida` | `region.csv`, region_id 26 (store 8 is in Merida) | Corrected to `Merida` |
| 9 | `recyclable` and `low_fat` are blank for 44 % / 65 % of products | 687 and 1,008 blanks | Treated blank as "No" and wrote explicit Yes / No. Not used in the headline analysis |
| 10 | No product category in the raw data | `product.csv` only has brand + name | Derived `product_family` (Food / Drink / Non-Consumable) and 18 `product_department`s from the product name using explicit rules in `01_clean_data.py`; the script fails if any item is unmapped. This is an analyst-made classification, not source data |
| 11 | 1,387 customers (13 %) have a birth year before 1920 (age 78+) | `customer.csv` | Looks like synthetic data. Kept, but `age_group` is not used for any headline conclusion |
| 12 | 1,439 customers (14 %) never appear in the sales files | 10,281 in `customer.csv`, 8,842 with a purchase | Kept. Reported as "inactive customers" |
| 13 | Customers only shop in stores of their own country | Cross-tab of customer country vs store country is strictly diagonal | No fix needed. Useful context: store country = customer country |
| 14 | Customer table contains personal data (name, street address, account number) | `customer.csv` | Not loaded into the model. `dim_customer` keeps city / state / country and an anonymised `customer_label` |

## Checks that run automatically (`scripts/01_clean_data.py`)

* calendar has 730 unique days (1997-01-01 to 1998-12-31)
* every sales `stock_date` is on or before its `transaction_date`
* all 1997 returns are in 1997 and all 1998 returns are in 1998 (catches issue 1 if the format is wrong)
* no orphan keys: every `product_id`, `store_id`, `customer_id` in the facts exists in its dimension
* every store maps to a sales region
* every product maps to a department
