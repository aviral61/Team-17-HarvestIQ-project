import sys
from pathlib import Path

import pandas as pd

# How many quintals is one of each unit?
TO_QUINTAL = {"qtl": 1.0, "kg": 0.01, "bag": 0.65}

def add_quintals(df):
    """
        Adding QTY_QTL, every quantity in quintals.
        The originals are kept!
    """
    unit = df["UNIT"]. str.strip().str.lower()
    unknown = set(unit) - set(TO_QUINTAL)

    if unknown:
        raise ValueError(f"Unknown units: {unknown}")
    qty = pd.to_numeric(df["QTY"].str.replace(",", ""))
    out = df.copy()
    out["QTY_QTL"] = (qty * unit.map(TO_QUINTAL)).round(4)
    return out

def fill_farmer_codes (df):
    """
        Filling the missing PARTY_CODE(s) from another row with the same phone.
    """
    out = df.copy()
    phone = out["MOBILE"].str.replace(r"\D", "", regex = True).str[-10:]
    known = (out["PARTY_CODE"] != "") & (phone != "")
    phone_to_code = dict(zip(phone[known], out.loc[known, "PARTY_CODE"]))
    missing = out["PARTY_CODE"] == ""
    found = phone[missing].map(phone_to_code)
    out.loc[missing, "PARTY_CODE"] = found.fillna("UNKNOWN")
    return out

def remove_personal_data(df):
    """
        Dropping name, phone and village so they never reach an output.
    """
    return df.drop(columns = ["PARTY_NAME", "MOBILE", "VILLAGE"])

def main(raw_folder):
    files = sorted(Path(raw_folder).glob("TVAG_areca_*.csv"))
    if not files:
        raise SystemExit("No ledger files found")
    frames = [pd.read_csv(f, dtype = str, keep_default_na = False) for f in files]
    df = pd.concat(frames, ignore_index = True)
    clean = remove_personal_data(fill_farmer_codes(add_quintals(df)))
    Path("data/clean").mkdir(parents = True, exist_ok = True)
    clean.to_parquet("data/clean/transactions.parquet", index = False)
    print("Rows in: ", len(df), "Rows out: ", len(clean))
    print("Unknown codes: ", (clean["PARTY_CODE"] == "UNKNOWN").sum())

if __name__ == "__main__":
    main(sys.argv[1])