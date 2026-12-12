
import pandas as pd
from pathlib import Path

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent

RAW_FILE = BASE_DIR / "data" / "raw" / "data.csv"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# Load dataset
df = pd.read_csv(RAW_FILE, encoding="ISO-8859-1")

print("Original shape:", df.shape)

# 1. Remove exact duplicates
df = df.drop_duplicates()

# 2. Handle missing descriptions
df["Description"] = df["Description"].fillna("Unknown Product")

# 3. Convert InvoiceDate to datetime
df["InvoiceDate"] = pd.to_datetime(
    df["InvoiceDate"],
    errors="coerce"
)

# 4. Convert CustomerID to nullable integer
df["CustomerID"] = df["CustomerID"].astype("Int64")

# 5. Separate invalid-price records for auditing
invalid_prices = df[df["UnitPrice"] <= 0].copy()

valid_sales = df[df["UnitPrice"] > 0].copy()

# 6. Calculate revenue
# Negative quantities are preserved as returns
valid_sales["Revenue"] = (
    valid_sales["Quantity"] * valid_sales["UnitPrice"]
)

# 7. Remove records with invalid invoice dates
valid_sales = valid_sales.dropna(subset=["InvoiceDate"])

# 8. Save cleaned dataset
valid_sales.to_csv(
    PROCESSED_DIR / "cleaned_retail.csv",
    index=False
)

# Save invalid price records separately
invalid_prices.to_csv(
    PROCESSED_DIR / "invalid_prices.csv",
    index=False
)

# Cleaning summary
print("\n========== CLEANING SUMMARY ==========")
print("Original records: 541909")
print("Records after duplicate removal:", len(df))
print("Invalid price records:", len(invalid_prices))
print("Final cleaned records:", len(valid_sales))
print("Missing Customer IDs:", valid_sales["CustomerID"].isna().sum())
print("Negative quantity records:", (valid_sales["Quantity"] < 0).sum())

print("\nCleaned dataset saved successfully!")
