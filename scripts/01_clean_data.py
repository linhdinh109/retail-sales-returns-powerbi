"""
01_clean_data.py
Turn the 9 raw CSV files into a clean star schema that loads into Power BI without surprises.

Run from the repo root:
    python scripts/01_clean_data.py

Input : data/raw/*.csv
Output: data/processed/*.csv  (dim_date, dim_product, dim_customer, dim_store, fact_sales, fact_returns)

What this script fixes (see docs/DATA_QUALITY_LOG.md for the full list):
  1. return_transaction_1998.csv uses DD/MM/YYYY, every other file uses MM/DD/YYYY.
  2. Dates are written to ISO (YYYY-MM-DD) so Power BI never guesses the format from the PC locale.
  3. Revenue / cost / return value are not in the raw data -> derived from product price and cost.
  4. Region table typo ("Marida" -> "Merida").
  5. Blank recyclable / low_fat flags -> explicit Yes / No.
  6. Product family + department are derived from the product name (the raw data has no category).
  7. Customer PII (name, street address, account number, postal code) is NOT carried into the model.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

US = "%m/%d/%Y"   # month first
EU = "%d/%m/%Y"   # day first


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(RAW / name)


# --------------------------------------------------------------------------------------
# DIM_DATE
# --------------------------------------------------------------------------------------
cal = read("calendar.csv")
cal["date"] = pd.to_datetime(cal["date"], format=US)
assert cal["date"].is_unique and cal["date"].min() == pd.Timestamp("1997-01-01") \
    and cal["date"].max() == pd.Timestamp("1998-12-31"), "calendar must be 730 unique days"

dim_date = pd.DataFrame({"date": cal["date"].sort_values().values})
d = dim_date["date"]
dim_date["year"] = d.dt.year
dim_date["quarter"] = "Q" + d.dt.quarter.astype(str)
dim_date["month_num"] = d.dt.month
dim_date["month_name"] = d.dt.strftime("%b")
dim_date["year_month"] = d.dt.strftime("%Y-%m")
dim_date["day_of_month"] = d.dt.day
dim_date["weekday_num"] = d.dt.dayofweek + 1            # Monday = 1
dim_date["weekday_name"] = d.dt.strftime("%a")
dim_date["is_weekend"] = np.where(d.dt.dayofweek >= 5, "Weekend", "Weekday")
dim_date["date"] = d.dt.strftime("%Y-%m-%d")

# --------------------------------------------------------------------------------------
# DIM_PRODUCT  (+ derived family / department)
# --------------------------------------------------------------------------------------
prod = read("product.csv")
prod["item"] = [n[len(b):].strip() for n, b in zip(prod["product_name"], prod["product_brand"])]

FRESH = {
    "Asparagus", "Baby Onion", "Beets", "Broccoli", "Cantelope", "Cauliflower", "Corn on the Cob",
    "Elephant Garlic", "Fancy Plums", "Plums", "Firm Tofu", "Fresh Lima Beans", "Fuji Apples", "Garlic",
    "Golden Delcious Apples", "Macintosh Apples", "Red Delcious Apples", "Green Pepper", "Red Pepper",
    "Honey Dew", "Lemons", "Limes", "Lettuce", "Mandarin Oranges", "Mushrooms", "Shitake Mushrooms",
    "New Potatos", "Potatos", "Onions", "Sweet Onion", "Oranges", "Peaches", "Squash", "Summer Squash",
    "Sweet Peas", "Tangerines", "Tomatos",
}


def word(i: str, *words: str) -> bool:
    """True if any of `words` appears as a whole word (so 'cola' does not match 'chocolate')."""
    return any(re.search(rf"\b{re.escape(w)}\b", i) for w in words)


def department(item: str) -> str:
    i = item.lower()
    # order matters: the first matching rule wins
    if any(k in i for k in ("beer", "wine", "chardonnay")):
        return "Alcoholic Beverages"
    if "malted milk" in i or "chocolate bar" in i or "candy bar" in i or i.endswith("mints") \
            or "bubble gum" in i:
        return "Candy & Gum"
    if any(k in i for k in ("popsicle", "ice cream", "waffle", "french fries", "tv dinner", "pizza",
                            "frozen ")):
        return "Frozen Foods"
    if i == "canned peanuts":
        return "Snacks & Dried Fruit"
    if "soup" in i or i.startswith("canned ") or i.startswith("fancy canned") or "large canned" in i \
            or i in {"creamed corn", "tomato sauce"}:
        return "Canned Foods & Soup"
    if word(i, "juice", "drink", "soda", "cola", "coffee") or i == "hot chocolate":
        return "Beverages"
    if "milk" in i or "yogurt" in i or "sour cream" in i or "egg" in i or i in {
            "buttermilk", "cheese spread", "head cheese"} or (
            "cheese" in i and "cracker" not in i and "dip" not in i):
        return "Dairy & Eggs"
    if item in FRESH:
        return "Produce"
    if word(i, "hot dogs", "bologna", "hamburger", "chicken", "turkey", "ham", "corned beef",
            "pimento", "lox", "scallops", "slaw", "salad"):
        return "Meat, Seafood & Deli"
    if any(k in i for k in ("bread", "bagel", "muffin", "donut")):
        return "Bakery"
    if any(k in i for k in ("chips", "popcorn", "pretzel", "cracker", "cookie", "brownies", "dip",
                            "fruit roll", "jerky", "nuts", "almonds", "walnuts", "dried", "raisins", "fondue")):
        return "Snacks & Dried Fruit"
    if any(k in i for k in ("oatmeal", "grits", "puffs", "pancake mix")):
        return "Breakfast & Cereal"
    if any(k in i for k in ("rice", "spaghetti", "ravioli", "manicotti")):
        return "Pasta & Rice"
    if word(i, "sugar", "salt", "pepper", "oregano", "oil", "jam", "jelly", "preserves", "butter"):
        return "Pantry & Spreads"
    if any(k in i for k in ("toothpast", "toothbrush", "deodorant", "shampoo", "conditioner", "mouthwash",
                            "aspirin", "ibuprofen", "acetominifen", "nasal", "cold remedy")):
        return "Health & Personal Care"
    if any(k in i for k in ("detergent", "cleaner", "scrubber", "sponge", "toilet brush", "freshener")):
        return "Household & Cleaning"
    if any(k in i for k in ("tissue", "toilet paper", "paper towels", "napkins", "paper plates",
                            "paper cups", "plastic")):
        return "Paper & Disposables"
    if any(k in i for k in ("battery", "batteries", "lightbulb", "scissors", "screw driver", "frying pan",
                            "candles")):
        return "Hardware & Electrical"
    if word(i, "map") or any(k in i for k in ("magazine", "sunglasses", "eyeglass")):
        return "Magazines & Accessories"
    return "UNMAPPED"


FAMILY = {
    "Beverages": "Drink", "Alcoholic Beverages": "Drink",
    "Health & Personal Care": "Non-Consumable", "Household & Cleaning": "Non-Consumable",
    "Paper & Disposables": "Non-Consumable", "Hardware & Electrical": "Non-Consumable",
    "Magazines & Accessories": "Non-Consumable",
}
prod["product_department"] = prod["item"].map(department)
unmapped = prod.loc[prod["product_department"] == "UNMAPPED", "item"].unique()
assert len(unmapped) == 0, f"Unmapped items: {unmapped}"
prod["product_family"] = prod["product_department"].map(FAMILY).fillna("Food")

prod["recyclable"] = np.where(prod["recyclable"].fillna(0).astype(int) == 1, "Yes", "No")
prod["low_fat"] = np.where(prod["low_fat"].fillna(0).astype(int) == 1, "Yes", "No")
prod["unit_margin"] = (prod["product_retail_price"] - prod["product_cost"]).round(2)
prod["unit_margin_pct"] = (prod["unit_margin"] / prod["product_retail_price"]).round(4)

dim_product = prod[[
    "product_id", "product_name", "product_brand", "item", "product_family", "product_department",
    "product_sku", "product_retail_price", "product_cost", "unit_margin", "unit_margin_pct",
    "product_weight", "recyclable", "low_fat",
]].rename(columns={"item": "product_item"})

# --------------------------------------------------------------------------------------
# DIM_STORE  (store + region, typo fixed)
# --------------------------------------------------------------------------------------
store = read("store.csv")
region = read("region.csv")
region["sales_district"] = region["sales_district"].replace({"Marida": "Merida"})
store = store.merge(region, on="region_id", how="left", validate="m:1")
assert store["sales_region"].notna().all(), "every store must map to a region"
store["first_opened_date"] = pd.to_datetime(store["first_opened_date"], format=US)
store["last_remodel_date"] = pd.to_datetime(store["last_remodel_date"], format=US)
store["grocery_sqft_pct"] = (store["grocery_sqft"] / store["total_sqft"]).round(4)

# --------------------------------------------------------------------------------------
# FACTS
# --------------------------------------------------------------------------------------
s97 = read("sales_transaction_1997.csv")
s98 = read("sales_transaction_1998.csv")
fact_sales = pd.concat([s97, s98], ignore_index=True)
for c in ("transaction_date", "stock_date"):
    fact_sales[c] = pd.to_datetime(fact_sales[c], format=US)
assert fact_sales["transaction_date"].dt.year.between(1997, 1998).all()
assert (fact_sales["stock_date"] <= fact_sales["transaction_date"]).all()
fact_sales["days_in_stock"] = (fact_sales["transaction_date"] - fact_sales["stock_date"]).dt.days

# Returns: 1997 file is MM/DD/YYYY, 1998 file is DD/MM/YYYY  <-- the trap
r97 = read("return_transaction_1997.csv")
r98 = read("return_transaction_1998.csv")
r97["return_date"] = pd.to_datetime(r97["return_date"], format=US)
r98["return_date"] = pd.to_datetime(r98["return_date"], format=EU)
assert r97["return_date"].dt.year.eq(1997).all() and r98["return_date"].dt.year.eq(1998).all()
fact_returns = pd.concat([r97, r98], ignore_index=True)

price = prod.set_index("product_id")["product_retail_price"]
cost = prod.set_index("product_id")["product_cost"]
fact_sales["revenue"] = (fact_sales["quantity"] * fact_sales["product_id"].map(price)).round(2)
fact_sales["cost"] = (fact_sales["quantity"] * fact_sales["product_id"].map(cost)).round(2)
fact_returns["return_value"] = (fact_returns["quantity"] * fact_returns["product_id"].map(price)).round(2)

# Referential integrity: nothing may point to a missing dimension row
for name, col, dim in [
    ("fact_sales", "product_id", prod["product_id"]), ("fact_sales", "store_id", store["store_id"]),
    ("fact_returns", "product_id", prod["product_id"]), ("fact_returns", "store_id", store["store_id"]),
]:
    frame = fact_sales if name == "fact_sales" else fact_returns
    assert frame[col].isin(dim).all(), f"{name}.{col} has orphan keys"

# Customers
cust = read("customer.csv")
assert fact_sales["customer_id"].isin(cust["customer_id"]).all()
cust["birthdate"] = pd.to_datetime(cust["birthdate"], format=US)
cust["acct_open_date"] = pd.to_datetime(cust["acct_open_date"], format=US)
ref = pd.Timestamp("1998-12-31")
cust["age"] = ((ref - cust["birthdate"]).dt.days // 365.25).astype(int)
cust["age_group"] = pd.cut(cust["age"], bins=[0, 29, 39, 49, 59, 69, 200],
                           labels=["Under 30", "30-39", "40-49", "50-59", "60-69", "70+"]).astype(str)
cust["age_group_sort"] = cust["age_group"].map({"Under 30": 1, "30-39": 2, "40-49": 3, "50-59": 4, "60-69": 5, "70+": 6})
cust["marital_status"] = cust["marital_status"].map({"M": "Married", "S": "Single"})
cust["gender"] = cust["gender"].map({"M": "Male", "F": "Female"})
cust["homeowner"] = cust["homeowner"].map({"Y": "Yes", "N": "No"})
cust["income_sort"] = cust["yearly_income"].map({
    "$10K - $30K": 1, "$30K - $50K": 2, "$50K - $70K": 3, "$70K - $90K": 4,
    "$90K - $110K": 5, "$110K - $130K": 6, "$130K - $150K": 7, "$150K +": 8})
cust["member_card_sort"] = cust["member_card"].map({"Normal": 1, "Bronze": 2, "Silver": 3, "Golden": 4})
cust["education_sort"] = cust["education"].map({
    "Partial High School": 1, "High School Degree": 2, "Partial College": 3,
    "Bachelors Degree": 4, "Graduate Degree": 5})
assert cust[["income_sort", "member_card_sort", "education_sort"]].notna().all().all()
cust["customer_name"] = (cust["first_name"].fillna("") + " " + cust["last_name"].fillna("")).str.strip()
cust["customer_label"] = "Customer " + cust["customer_id"].astype(str)   # anonymised label for visuals

dim_customer = cust[[
    "customer_id", "customer_label", "customer_city", "customer_state_province", "customer_country",
    "gender", "marital_status", "age", "age_group", "age_group_sort", "yearly_income", "income_sort", "education",
    "education_sort", "occupation", "homeowner", "total_children", "num_children_at_home",
    "member_card", "member_card_sort", "acct_open_date",
]]

# Store cohort: which stores have sales data in BOTH years (like-for-like comparison)
yrs = fact_sales.groupby("store_id")["transaction_date"].agg(lambda x: sorted(x.dt.year.unique()))
both = {sid for sid, y in yrs.items() if y == [1997, 1998]}
store["data_cohort"] = np.where(store["store_id"].isin(both), "Has 1997 + 1998 data", "1998 data only")
store["has_return_data"] = np.where(store["store_id"].isin(fact_returns["store_id"].unique()), "Yes", "No")

dim_store = store[[
    "store_id", "store_name", "store_type", "store_city", "store_state", "store_country", "sales_region",
    "sales_district", "total_sqft", "grocery_sqft", "grocery_sqft_pct", "first_opened_date",
    "last_remodel_date", "data_cohort", "has_return_data",
]]

# --------------------------------------------------------------------------------------
# WRITE
# --------------------------------------------------------------------------------------
for c in ("transaction_date", "stock_date"):
    fact_sales[c] = fact_sales[c].dt.strftime("%Y-%m-%d")
fact_returns["return_date"] = fact_returns["return_date"].dt.strftime("%Y-%m-%d")
for c in ("first_opened_date", "last_remodel_date"):
    dim_store[c] = dim_store[c].dt.strftime("%Y-%m-%d")
dim_customer = dim_customer.assign(acct_open_date=dim_customer["acct_open_date"].dt.strftime("%Y-%m-%d"))

fact_sales.insert(0, "sales_line_id", np.arange(1, len(fact_sales) + 1))
fact_returns.insert(0, "return_line_id", np.arange(1, len(fact_returns) + 1))

tables = {
    "dim_date": dim_date, "dim_product": dim_product, "dim_customer": dim_customer,
    "dim_store": dim_store, "fact_sales": fact_sales, "fact_returns": fact_returns,
}
for name, df in tables.items():
    df.to_csv(OUT / f"{name}.csv", index=False)
    print(f"{name:14s} {len(df):>8,d} rows  {df.shape[1]:>2d} cols")

print("\nAll integrity checks passed.")
