#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os, json, sys, time, math, pathlib, traceback
from datetime import datetime
import numpy as np
import pandas as pd

OUT = pathlib.Path("data")
MANUAL = pathlib.Path("manual_data")
OUT.mkdir(exist_ok=True, parents=True)

def lazy_imports():
    global nasdaqdatalink, yfinance
    try:
        import nasdaqdatalink
    except Exception:
        nasdaqdatalink = None
    try:
        import yfinance as yfinance
    except Exception:
        yfinance = None

def load_mapping():
    with open("mapping.json","r",encoding="utf-8") as f:
        return json.load(f)

def fetch_datalink(code, start):
    if nasdaqdatalink is None:
        print("[WARN] nasdaq-data-link not installed")
        return None
    api_key = os.environ.get("NASDAQ_DATA_LINK_API_KEY") or os.environ.get("QUANDL_API_KEY")
    if api_key:
        nasdaqdatalink.ApiConfig.api_key = api_key
    try:
        df = nasdaqdatalink.get(code, start_date=start.strftime("%Y-%m-%d"))
        if df is None or df.empty:
            return None
        if "Settle" in df.columns and "Last" in df.columns:
            close = df["Settle"].fillna(df["Last"])
        elif "Settle" in df.columns:
            close = df["Settle"]
        elif "Last" in df.columns:
            close = df["Last"]
        else:
            # best effort
            cand = [c for c in df.columns if c.lower() in ("close","settle","last")]
            close = df[cand[0]] if cand else None
        if close is None:
            return None
        out = pd.DataFrame(index=pd.to_datetime(df.index))
        out["Open"] = df.get("Open", close)
        out["High"] = df.get("High", close)
        out["Low"]  = df.get("Low", close)
        out["Close"]= close
        out["Volume"]= df.get("Volume", np.nan)
        return out.sort_index()
    except Exception as e:
        print(f"[WARN] datalink failed {code}: {e}")
        return None

def fetch_yahoo(ticker, start):
    if yfinance is None:
        print("[WARN] yfinance not installed")
        return None
    try:
        df = yfinance.download(ticker, start=start.strftime("%Y-%m-%d"), progress=False, auto_adjust=False)
        if df is None or df.empty:
            return None
        df.index = pd.to_datetime(df.index)
        return df.rename(columns={"Open":"Open","High":"High","Low":"Low","Close":"Close","Volume":"Volume"})[["Open","High","Low","Close","Volume"]].sort_index()
    except Exception as e:
        print(f"[WARN] yahoo failed {ticker}: {e}")
        return None

def fetch_manual(symbol):
    path = MANUAL / f"{symbol}.csv"
    if not path.exists():
        print(f"[ACTION] Place CSV: manual_data/{symbol}.csv")
        return None
    df = pd.read_csv(path)
    cols = {c.lower(): c for c in df.columns}
    need = {"date","open","high","low","close"}
    if not need.issubset(cols):
        raise ValueError(f"{path} must have Date,Open,High,Low,Close")
    df = df.rename(columns={cols["date"]:"Date", cols["open"]:"Open", cols["high"]:"High", cols["low"]:"Low", cols["close"]:"Close"})
    if "Volume" not in df.columns:
        df["Volume"] = np.nan
    df["Date"] = pd.to_datetime(df["Date"])
    return df.set_index("Date")[["Open","High","Low","Close","Volume"]].sort_index()

def nd_aggregate(df, n):
    df = df.dropna(subset=["Open","High","Low","Close"])
    idx = np.arange(len(df))
    g = df.copy()
    g["__g"] = idx // n
    agg = g.groupby("__g").agg(Open=("Open","first"), High=("High","max"), Low=("Low","min"), Close=("Close","last"), Volume=("Volume","sum"))
    end_dates = g.groupby("__g").apply(lambda x: x.index.max())
    agg.index = pd.to_datetime(end_dates.values)
    return agg.sort_index()

def atr_wilder(ohlc, period=14):
    high, low, close = ohlc["High"], ohlc["Low"], ohlc["Close"]
    prev = close.shift(1)
    tr = pd.concat([(high-low), (high-prev).abs(), (low-prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/period, adjust=False).mean()
    return atr

def main():
    lazy_imports()
    start = pd.Timestamp.today().normalize() - pd.DateOffset(years=5)
    mapping = load_mapping()
    rows = []
    for sym, meta in mapping.items():
        print(f"\n=== {sym} ===")
        df = None
        for prov in meta["providers"]:
            if prov["type"] == "datalink":
                df = fetch_datalink(prov["code"], start)
            elif prov["type"] == "yahoo":
                df = fetch_yahoo(prov["code"], start)
            elif prov["type"] == "manual":
                df = fetch_manual(sym)
            if df is not None and not df.empty:
                print(f"[OK] source={prov['type']} code={prov['code']} rows={len(df)}")
                break
            else:
                print(f"[TRY NEXT] {prov['type']} {prov['code']}")
        if df is None or df.empty:
            print(f"[SKIP] No data for {sym}")
            continue
        # save daily
        df.to_csv(OUT / f"{sym}_daily.csv")
        # build 2D/3D/4D and ATR means
        summary = {"symbol": sym}
        for n in (2,3,4):
            nd = nd_aggregate(df, n)
            atr = atr_wilder(nd, period=14).dropna()
            mean_atr = float(atr.mean()) if not atr.empty else float("nan")
            nd.to_csv(OUT / f"{sym}_{n}D.csv")
            summary[f"ATR{n}D_mean"] = mean_atr
        rows.append(summary)
    if rows:
        out = pd.DataFrame(rows).set_index("symbol").sort_index()
        out.to_csv(OUT / "atr_summary.csv")
        print("\nSaved data/atr_summary.csv")
        print(out)
    else:
        print("No outputs. Check mapping/providers or provide manual CSVs.")

if __name__ == "__main__":
    main()
