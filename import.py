import pandas as pd

df = pd.read_csv("hf://datasets/datahiveai/ycombinator-companies/yc-companies.csv")
df.to_csv("yc_all_raw.csv", index=False)   # save a local copy so you don't re-download each run

def has_india(col):
    return df[col].astype(str).str.contains("India", case=False, na=False)

india = df[has_india("Country") | has_india("Regions") | has_india("Location")]

print("India companies:", len(india))
print("\nStatus:\n", india["Status"].value_counts())
print("\nHiring:\n", india["Is Hiring"].value_counts())
print("\nTop industries:\n", india["Industry"].value_counts().head(10))
print("\nTeam size:\n", india["Team Size"].describe())

india.to_csv("india_startups_raw.csv", index=False)