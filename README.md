# Retail Sales & Returns Analysis (Power BI)

A Power BI analysis of two years of sales and returns for a 24-store grocery chain across the USA, Mexico and Canada: where the business is really growing, where floor space is under-used, and where the data cannot be trusted.

**Tools:** Power BI Desktop · DAX · Python (pandas) · star-schema modelling

## Dashboard

> Open `powerbi/retail_sales_returns.pbix` in Power BI Desktop (Windows). A PDF export is in the repo root. Purple/pink light theme: `powerbi/theme_purple_light.json`.

| Executive summary | Stores & regions |
|---|---|
| ![Executive summary](images/01_executive_summary.png) | ![Stores and regions](images/02_stores_regions.png) |
| **Products & returns** | **Customers** |
| ![Products and returns](images/03_products_returns.png) | ![Customers](images/04_customers.png) |

## Business question

*How are sales and returns performing, and where are the opportunities to improve?*

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Real growth is +8.4 %, not +112 %.** Revenue went from $565K (1997) to $1.20M (1998), but only 13 of 24 stores have 1997 data. | Like-for-like on the 13 stores with both years: $565K → $613K. About 49 % of 1998 revenue comes from stores with no 1997 history |
| 2 | **Margin is flat (~59.7 %) everywhere**, so margin mix is not the lever. | Stores 59.6–59.9 %, regions 59.6–59.8 %, departments 57.6–61.2 % |
| 3 | **Floor space productivity varies 15x.** Small and Mid-Size Grocery stores hold 36 % of floor space but produce ~10 % of revenue. | 1998 revenue per sq ft: Deluxe $2.84, Supermarket $2.13, Mid-Size $0.68, Small Grocery $0.18 |
| 4 | **Returns are low and stable (~1 % of units)** and no department stands out beyond noise. | 0.99 % overall; departments 0.92–1.10 %; like-for-like 0.99 % → 0.97 % |
| 5 | **Revenue is concentrated in a minority of customers.** The top 20 % of customers generate ~58 % of revenue and 14 % of customers never bought. Loyalty tiers barely separate spend. | Revenue per customer: Golden $220, Bronze $201, Normal $195, Silver $178; 1,439 of 10,281 customers inactive |
| 6 | **Strong Q4 seasonality.** Nov–Dec monthly revenue is 1.32x the Jan–Oct average (13 like-for-like stores, 1998). | July 1998's apparent -7.5 % is two outlier days in store 13 in July 1997; excluding that store July is +4.4 % |

**Suggested actions (hypotheses to test, not conclusions):** review the Small / Mid-Size Grocery formats (space re-allocation or format change); fix returns capture in the four stores that report none; run a reactivation campaign for the 1,439 inactive customers; redesign tier benefits; plan Q4 stock and staffing.

## Data model

Star schema with two fact tables and four dimensions.

```
                       dim_date
                          │ 1
              ┌───────────┴───────────┐
              *                       *
        fact_sales               fact_returns
        │ *   │ *   │ *           │ *   │ *
        1     1     1             1     1
 dim_customer  dim_product   dim_store  (dim_product and dim_store serve both facts)
```

| Table | Rows | Grain |
|---|---|---|
| `fact_sales` | 269,720 | one product line sold (date, product, customer, store, quantity, revenue, cost) |
| `fact_returns` | 7,087 | one product line returned (date, product, store, quantity, return value) |
| `dim_product` | 1,560 | product (brand, derived family and department, price, cost) |
| `dim_store` | 24 | store (type, region, square footage, data cohort) |
| `dim_customer` | 10,281 | customer (membership card, income, age group, education) |
| `dim_date` | 730 | calendar day, 1 Jan 1997 – 31 Dec 1998 |

25 DAX measures cover sales, returns, like-for-like growth, store productivity and customer concentration: [`powerbi/measures.dax`](powerbi/measures.dax).

## Data quality (what I found and did about it)

Full detail in [`docs/DATA_QUALITY_LOG.md`](docs/DATA_QUALITY_LOG.md). The ones that change the answer:

* **Mixed date formats.** The 1998 returns file is DD/MM/YYYY; all other files are MM/DD/YYYY. Parsed per file, validated automatically, exported as ISO dates.
* **Uneven store coverage.** 13 stores report 1997, 24 report 1998. Added a `data_cohort` flag so like-for-like comparison is possible.
* **Four stores have no return records at all**, and returns carry no customer ID. Flagged on the dashboard instead of hidden.
* No revenue column in the raw data: revenue, cost and return value are derived from product price and cost (returns assumed refunded at retail price).

## Repository structure

```
├── data/raw/                  original CSV files (not committed by default)
├── data/processed/            cleaned star schema loaded into Power BI
├── scripts/
│   ├── 01_clean_data.py       cleaning + integrity checks
│   └── 02_analysis_reference.py   reference numbers to validate the DAX
├── powerbi/
│   ├── measures.dax           all measures, with expected values
│   ├── measures_mom.dax       month-over-month % measures (KPI cards)
│   ├── measures_mom_text.dax  "▲ x% vs last month" label measures
│   ├── theme_purple_light.json
│   └── retail_sales_returns.pbix
├── docs/
│   ├── DATA_QUALITY_LOG.md
│   ├── analysis_reference.md
│   └── HUONG_DAN_POWERBI.md   step-by-step build guide (Vietnamese)
├── retail_sales_returns_dashboard.pdf
└── images/                    dashboard screenshots (01_executive_summary.png ... 04_customers.png)
```

## Reproduce

```bash
pip install -r requirements.txt
python scripts/01_clean_data.py                 # raw -> data/processed
python scripts/02_analysis_reference.py --save  # reference numbers
```

Then open Power BI Desktop, load the six CSVs from `data/processed/`, create the relationships described in the guide and paste the measures from `powerbi/measures.dax`.

## Assumptions and limitations

* Returns are valued at retail price (full refund assumed).
* Product family and department are derived from product names by explicit rules; they are not source data.
* Revenue per sq ft uses total store area, not selling area, and is not adjusted for store age or local market size.
* Return-rate differences between brands and departments are small and based on few events; treat them as a watch-list.
* The dataset appears to be synthetic (uniform margins, uniform return rates), so conclusions illustrate the method more than they describe a real retailer.

## Author

Đinh Thị Phương Linh · linhjoyce109@gmail.com
