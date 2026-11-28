"""
02_analysis_reference.py
Compute the headline numbers in pandas so you can check your Power BI DAX measures against them.
(If a DAX result differs from a number printed here, the DAX or the model has a bug.)

Run from the repo root:
    python scripts/02_analysis_reference.py            # prints to the console
    python scripts/02_analysis_reference.py --save     # also writes docs/analysis_reference.md
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
rd = lambda n, **k: pd.read_csv(P / f"{n}.csv", **k)

sales = rd("fact_sales", parse_dates=["transaction_date"])
rets = rd("fact_returns", parse_dates=["return_date"])
prod, store, cust = rd("dim_product"), rd("dim_store"), rd("dim_customer")

sales["year"] = sales["transaction_date"].dt.year
sales["month"] = sales["transaction_date"].dt.month
rets["year"] = rets["return_date"].dt.year
rets["month"] = rets["return_date"].dt.month

S = sales.merge(prod[["product_id", "product_name", "product_brand", "product_item", "product_family", "product_department"]],
                on="product_id").merge(store[["store_id", "store_name", "store_type", "store_country",
                                              "sales_region", "total_sqft", "data_cohort", "has_return_data"]],
                                       on="store_id").merge(
    cust[["customer_id", "member_card", "yearly_income", "age_group", "customer_country"]],
    on="customer_id")
R = rets.merge(prod[["product_id", "product_name", "product_brand", "product_item", "product_family", "product_department"]],
               on="product_id").merge(store[["store_id", "store_name", "store_type", "store_country",
                                             "sales_region", "data_cohort"]], on="store_id")

out = []


def section(title, df=None, note=None):
    out.append(f"\n### {title}\n")
    if note:
        out.append(f"_{note}_\n")
    if df is not None:
        out.append(df.to_markdown(floatfmt=",.2f") if hasattr(df, "to_markdown") else str(df))
    out.append("")


def kpis(s, r):
    rev, cost, units = s["revenue"].sum(), s["cost"].sum(), s["quantity"].sum()
    return pd.Series({
        "Revenue": rev, "Cost": cost, "Gross Profit": rev - cost, "Gross Margin %": (rev - cost) / rev * 100,
        "Units Sold": units, "Units Returned": r["quantity"].sum(), "Return Value": r["return_value"].sum(),
        "Return Rate % (units)": r["quantity"].sum() / units * 100,
        "Return Rate % (value)": r["return_value"].sum() / rev * 100,
        "Net Revenue": rev - r["return_value"].sum(),
    })


# 1. Headline
overall = kpis(S, R).round(2)
section("1. Headline KPIs (1997-1998, all stores)", overall.to_frame("value"))

# 2. Year view, all stores vs like-for-like
by_year = pd.DataFrame({y: kpis(S[S.year == y], R[R.year == y]) for y in (1997, 1998)}).round(2)
section("2a. By year - ALL stores (not comparable: 13 stores in 1997, 24 in 1998)", by_year)
lfl = "Has 1997 + 1998 data"
by_year_l = pd.DataFrame({y: kpis(S[(S.year == y) & (S.data_cohort == lfl)],
                                  R[(R.year == y) & (R.data_cohort == lfl)]) for y in (1997, 1998)}).round(2)
by_year_l["YoY %"] = ((by_year_l[1998] / by_year_l[1997] - 1) * 100).round(2)
section("2b. By year - LIKE-FOR-LIKE (the 13 stores with sales in both years)", by_year_l)

# 3. Store league table
st = S.groupby(["store_id", "store_name", "store_type", "store_country", "total_sqft", "data_cohort",
                "has_return_data"]).agg(revenue=("revenue", "sum"), cost=("cost", "sum"),
                                        units=("quantity", "sum")).reset_index()
rr = R.groupby("store_id").agg(ret_units=("quantity", "sum"), ret_value=("return_value", "sum"))
st = st.merge(rr, on="store_id", how="left").fillna({"ret_units": 0, "ret_value": 0})
st["margin_%"] = ((st.revenue - st.cost) / st.revenue * 100).round(1)
st["return_rate_%"] = (st.ret_units / st.units * 100).round(2)
st["rev_per_sqft"] = (st.revenue / st.total_sqft).round(2)
st = st.sort_values("revenue", ascending=False)
section("3. Store league table (1997+1998)", st[["store_id", "store_type", "store_country", "data_cohort",
                                                 "revenue", "margin_%", "units", "ret_units", "return_rate_%",
                                                 "rev_per_sqft", "has_return_data"]].round(2).set_index("store_id"))

# 4. Store type
stt = st.groupby("store_type").agg(stores=("store_id", "count"), revenue=("revenue", "sum"), units=("units", "sum"),
                                   ret_units=("ret_units", "sum"), sqft=("total_sqft", "sum"))
stt["return_rate_%"] = (stt.ret_units / stt.units * 100).round(2)
stt["rev_per_sqft"] = (stt.revenue / stt.sqft).round(2)
section("4. By store type", stt.round(2))

# 5. Country / region
for key, title in [("store_country", "5a. By country"), ("sales_region", "5b. By sales region")]:
    g = S.groupby(key).agg(revenue=("revenue", "sum"), cost=("cost", "sum"), units=("quantity", "sum"))
    g = g.join(R.groupby(key).agg(ret_units=("quantity", "sum"), ret_value=("return_value", "sum"))).fillna(0)
    g["margin_%"] = ((g.revenue - g.cost) / g.revenue * 100).round(1)
    g["return_rate_%"] = (g.ret_units / g.units * 100).round(2)
    section(title, g.round(2).sort_values("revenue", ascending=False))

# 6. Department / family
g = S.groupby(["product_family", "product_department"]).agg(revenue=("revenue", "sum"), cost=("cost", "sum"),
                                                            units=("quantity", "sum"))
g = g.join(R.groupby(["product_family", "product_department"]).agg(ret_units=("quantity", "sum"),
                                                                  ret_value=("return_value", "sum"))).fillna(0)
g["margin_%"] = ((g.revenue - g.cost) / g.revenue * 100).round(1)
g["return_rate_%"] = (g.ret_units / g.units * 100).round(2)
g["rev_share_%"] = (g.revenue / g.revenue.sum() * 100).round(1)
section("6. By department", g.round(2).sort_values("revenue", ascending=False))

# 7. Brands: biggest / smallest return rate (min 2,000 units sold to avoid noise)
b = S.groupby("product_brand").agg(revenue=("revenue", "sum"), cost=("cost", "sum"), units=("quantity", "sum"))
b = b.join(R.groupby("product_brand").agg(ret_units=("quantity", "sum"), ret_value=("return_value", "sum"))).fillna(0)
b["margin_%"] = ((b.revenue - b.cost) / b.revenue * 100).round(1)
b["return_rate_%"] = (b.ret_units / b.units * 100).round(2)
big = b[b.units >= 2000]
section("7a. Top 10 brands by revenue", b.sort_values("revenue", ascending=False).head(10).round(2))
section("7b. Highest return rate brands (>= 2,000 units sold)", big.sort_values("return_rate_%", ascending=False).head(10).round(2))
section("7c. Lowest margin brands (>= 2,000 units sold)", big.sort_values("margin_%").head(10).round(2))

# 8. Products with the most returned units
p = S.groupby(["product_id", "product_name"]).agg(units=("quantity", "sum"), revenue=("revenue", "sum"))
p = p.join(R.groupby(["product_id", "product_name"]).agg(ret_units=("quantity", "sum"), ret_value=("return_value", "sum"))).fillna(0)
p["return_rate_%"] = (p.ret_units / p.units * 100).round(2)
section("8. Top 10 products by returned units", p.sort_values("ret_units", ascending=False).head(10).round(2))

# 9. Seasonality (like-for-like stores only, 1998)
m = S[(S.data_cohort == lfl)].groupby(["year", "month"]).agg(revenue=("revenue", "sum")).unstack(0)
m.columns = [f"rev_{c[1]}" for c in m.columns]
m["YoY_%"] = ((m.rev_1998 / m.rev_1997 - 1) * 100).round(1)
mr = R[(R.data_cohort == lfl)].groupby(["year", "month"]).agg(u=("quantity", "sum")).unstack(0)
mu = S[(S.data_cohort == lfl)].groupby(["year", "month"]).agg(u=("quantity", "sum")).unstack(0)
m["ret_rate_1997_%"] = (mr[("u", 1997)] / mu[("u", 1997)] * 100).round(2)
m["ret_rate_1998_%"] = (mr[("u", 1998)] / mu[("u", 1998)] * 100).round(2)
section("9. Monthly revenue and return rate, like-for-like stores", m.round(2),
        note="Q4 peak: compare Nov-Dec with the Jan-Oct average.")

# 10. Customers
c = S.groupby("member_card").agg(revenue=("revenue", "sum"), cost=("cost", "sum"), units=("quantity", "sum"),
                                 customers=("customer_id", "nunique"), lines=("sales_line_id", "count"))
c["revenue_per_customer"] = (c.revenue / c.customers).round(2)
c["margin_%"] = ((c.revenue - c.cost) / c.revenue * 100).round(1)
c["avg_units_per_line"] = (c.units / c.lines).round(2)
section("10a. By member card", c.round(2).loc[["Normal", "Bronze", "Silver", "Golden"]])
inc_order = ["$10K - $30K", "$30K - $50K", "$50K - $70K", "$70K - $90K", "$90K - $110K", "$110K - $130K",
             "$130K - $150K", "$150K +"]
c2 = S.groupby("yearly_income").agg(revenue=("revenue", "sum"), customers=("customer_id", "nunique"))
c2["revenue_per_customer"] = (c2.revenue / c2.customers).round(2)
section("10b. By yearly income", c2.round(2).loc[inc_order])
active = S["customer_id"].nunique()
section("10c. Customer coverage", pd.Series({"customers in dim_customer": len(cust), "customers with >= 1 purchase": active,
                                              "customers with no purchase": len(cust) - active,
                                              "% inactive": round((len(cust) - active) / len(cust) * 100, 1)}).to_frame("value"))

# 11. Concentration (Pareto) of customers and products
cr = S.groupby("customer_id").revenue.sum().sort_values(ascending=False)
pr = S.groupby("product_id").revenue.sum().sort_values(ascending=False)
section("11. Concentration", pd.Series({
    "top 20% customers share of revenue %": round(cr.head(int(len(cr) * .2)).sum() / cr.sum() * 100, 1),
    "top 20% products share of revenue %": round(pr.head(int(len(pr) * .2)).sum() / pr.sum() * 100, 1),
}).to_frame("value"))

# 12. Data-quality facts that matter for the dashboard
sk = sales.groupby(["store_id", "year"]).size().unstack().fillna(0)
rt_pairs = rets.merge(sales[["store_id", "product_id", "year"]].drop_duplicates(), on=["store_id", "product_id", "year"],
                      how="left", indicator=True)
orphan = (rt_pairs["_merge"] == "left_only").mean() * 100
section("12. Data-quality facts", pd.Series({
    "stores with sales in 1997": int((sk[1997] > 0).sum()), "stores with sales in 1998": int((sk[1998] > 0).sum()),
    "stores with NO return records at all": ", ".join(map(str, sorted(set(store.store_id) - set(rets.store_id)))),
    "exact duplicate sales rows": int(sales.drop(columns="sales_line_id").duplicated().sum()),
    "exact duplicate return rows": int(rets.drop(columns="return_line_id").duplicated().sum()),
    "% of return lines where that store never sold that product in that year": round(orphan, 1),
}).to_frame("value"))

text = "\n".join(map(str, out))
print(text)
if "--save" in sys.argv:
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "analysis_reference.md").write_text(
        "# Analysis reference values (computed in pandas)\n\nUse these numbers to validate the DAX measures "
        "in Power BI.\nGenerated by `scripts/02_analysis_reference.py`.\n" + text, encoding="utf-8")
    print("\nSaved docs/analysis_reference.md")
