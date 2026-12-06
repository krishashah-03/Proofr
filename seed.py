import pandas as pd, json

df = pd.read_csv("india_startups_raw.csv")

# ---- your preferences (edit these) ----
PREFERRED_INDUSTRIES = {"B2B", "Fintech", "Education"}
KEEP_TOP = 200

df["Is Hiring"] = df["Is Hiring"].fillna(False).astype(bool)
df["Team Size"] = pd.to_numeric(df["Team Size"], errors="coerce")

# ---- hard filters ----
f = df[
    (df["Status"] == "Active")
    & df["Team Size"].between(5, 500)
    & df["Website"].notna()
    & df["Founder 1 Name"].notna()
].copy()
print("After hard filters:", len(f))

# ---- preference score ----
def score(r):
    s = 0
    if r["Is Hiring"]: s += 3
    if r["Industry"] in PREFERRED_INDUSTRIES: s += 2
    if 10 <= r["Team Size"] <= 200: s += 2
    if pd.notna(r["Year Founded"]) and r["Year Founded"] >= 2018: s += 1
    if pd.notna(r["Founder 1 LinkedIn URL"]): s += 1
    return s

f["want_score"] = f.apply(score, axis=1)
f = f.sort_values(["want_score", "Team Size"], ascending=[False, True]).head(KEEP_TOP)

# ---- clean records: one company, nested founders ----
def clean(v):
    return None if pd.isna(v) else v

startups = []
for _, r in f.iterrows():
    founders = []
    for i in range(1, 7):
        name = r.get(f"Founder {i} Name")
        if pd.notna(name):
            founders.append({
                "name": name,
                "title": clean(r.get(f"Founder {i} Title")),
                "bio": clean(r.get(f"Founder {i} Bio")),
                "linkedin": clean(r.get(f"Founder {i} LinkedIn URL")),
                "twitter": clean(r.get(f"Founder {i} Twitter URL")),
                "avatar": clean(r.get(f"Founder {i} Avatar URL")),
                "email": None,            # filled in the email-finding step
                "email_status": "unknown",
            })
    startups.append({
        "id": clean(r["Slug"]),
        "name": r["Company Name"],
        "one_liner": clean(r["One Liner"]),
        "description": clean(r["Long Description"]),
        "website": r["Website"],
        "city": clean(r["City"]),
        "industry": clean(r["Industry"]),
        "subindustry": clean(r["Subindustry"]),
        "tags": clean(r["Tags"]),
        "team_size": int(r["Team Size"]),
        "year_founded": None if pd.isna(r["Year Founded"]) else int(r["Year Founded"]),
        "batch": clean(r["Batch"]),
        "is_hiring": bool(r["Is Hiring"]),
        "linkedin": clean(r["LinkedIn URL"]),
        "want_score": int(r["want_score"]),
        "founders": founders,
        "source": "datahiveai/ycombinator-companies (HF, CC BY-NC)",
    })

with open("startups.json", "w", encoding="utf-8") as fp:
    json.dump(startups, fp, indent=2, ensure_ascii=False)

print("Saved", len(startups), "startups,",
      sum(len(s["founders"]) for s in startups), "founders")
print("Hiring:", sum(s["is_hiring"] for s in startups))
print(pd.Series([s["industry"] for s in startups]).value_counts())