
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime

def _read_df(conn, query, params=()):
    return pd.read_sql_query(query, conn, params=params)

def compute_momentum_and_iteration(conn):
    # Build daily rating count per app
    metrics = _read_df(conn, "SELECT date, trackId, userRatingCount, averageUserRating, currentVersionReleaseDate FROM metrics")
    if metrics.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    metrics["date"] = pd.to_datetime(metrics["date"])
    # Rating velocity (7d)
    metrics = metrics.sort_values(["trackId", "date"])
    metrics["userRatingCount"] = metrics["userRatingCount"].fillna(0)
    metrics["delta7"] = metrics.groupby("trackId")["userRatingCount"].diff(7)
    # Momentum z-score across apps for the most recent date per app
    last_points = metrics.sort_values("date").groupby("trackId").tail(1)
    z = (last_points["delta7"] - last_points["delta7"].mean()) / (last_points["delta7"].std(ddof=0) + 1e-9)
    last_points["momentum_z"] = z.fillna(0)

    # Iteration speed: mean days between changes in currentVersionReleaseDate
    def _iteration_speed(g):
        d = g.sort_values("date")
        rel = d["currentVersionReleaseDate"].dropna().unique()
        if len(rel) <= 1:
            return np.nan
        # Parse dates and compute gaps between distinct release dates
        parsed = sorted([pd.to_datetime(x) for x in rel if pd.notnull(x)])
        gaps = np.diff(parsed) / np.timedelta64(1, 'D')
        if len(gaps) == 0: return np.nan
        return np.mean(gaps)

    iter_days = metrics.groupby("trackId").apply(_iteration_speed).reset_index(name="iter_days")
    # Low iteration score: invert so that fewer days between releases => higher score
    max_days = iter_days["iter_days"].max() if not iter_days["iter_days"].isna().all() else 30.0
    iter_days["low_iteration_score"] = (max_days - iter_days["iter_days"].fillna(max_days)) / max_days

    return metrics, last_points[["trackId","momentum_z"]], iter_days

def compute_localization_depth(conn):
    apps = pd.read_sql_query("SELECT trackId, languageCodes FROM apps", conn)
    if apps.empty:
        return pd.DataFrame()
    apps["lang_count"] = apps["languageCodes"].fillna("").apply(lambda s: len([x for x in s.split(",") if x]))
    return apps[["trackId","lang_count"]]

def compute_negative_pain(conn, lookback_days=90):
    rev = pd.read_sql_query("SELECT trackId, country, date, rating, sentiment FROM reviews", conn)
    if rev.empty:
        return pd.DataFrame(columns=["trackId","neg_pain_density"])
    rev["date"] = pd.to_datetime(rev["date"], errors="coerce")
    cutoff = pd.Timestamp.utcnow() - pd.Timedelta(days=lookback_days)
    rev = rev[rev["date"] >= cutoff]
    if rev.empty:
        return pd.DataFrame(columns=["trackId","neg_pain_density"])
    rev["is_negative"] = (rev["rating"].fillna(0) <= 2) | (rev["sentiment"].fillna(0) < -0.3)
    grp = rev.groupby("trackId")["is_negative"].agg(["mean","count"]).reset_index()
    grp.rename(columns={"mean":"neg_pain_density","count":"review_sample"}, inplace=True)
    return grp

def build_opportunity_scores(conn):
    apps = pd.read_sql_query("SELECT trackId, name, sellerName, primaryGenre, genres FROM apps", conn)
    if apps.empty:
        return pd.DataFrame()

    _, momentum, iteration = compute_momentum_and_iteration(conn)
    loc = compute_localization_depth(conn)
    pain = compute_negative_pain(conn, 90)

    # Normalize localization depth (higher = more localized -> subtract in score)
    if not loc.empty:
        loc["loc_norm"] = (loc["lang_count"] - loc["lang_count"].mean()) / (loc["lang_count"].std(ddof=0) + 1e-9)
    else:
        loc = pd.DataFrame(columns=["trackId","loc_norm"])

    df = apps.merge(momentum, on="trackId", how="left")              .merge(iteration[["trackId","low_iteration_score"]], on="trackId", how="left")              .merge(loc[["trackId","loc_norm"]], on="trackId", how="left")              .merge(pain[["trackId","neg_pain_density","review_sample"]], on="trackId", how="left")

    df.fillna({"momentum_z":0.0, "low_iteration_score":0.0, "loc_norm":0.0, "neg_pain_density":0.0, "review_sample":0}, inplace=True)

    # Opportunity score (weights are tunable)
    df["opportunity_score"] = (
        1.2 * df["momentum_z"] +
        1.0 * df["neg_pain_density"] +
        0.8 * df["low_iteration_score"] -
        0.6 * df["loc_norm"]
    )

    # Attach a rough niche using primaryGenre
    df["niche"] = df["primaryGenre"]
    df.sort_values("opportunity_score", ascending=False, inplace=True)
    return df

def shortlist_features(conn, top_k_per_niche=5):
    # Diff descriptions & release notes to spot feature themes among leaders
    apps = pd.read_sql_query("SELECT trackId, name FROM apps", conn)
    versions = pd.read_sql_query("SELECT trackId, version, releaseNotes FROM app_versions", conn)
    if apps.empty or versions.empty:
        return pd.DataFrame()

    # Keep only most recent two versions per app for a quick diff-ready dataset
    versions["ver_order"] = versions.groupby("trackId")["version"].transform(lambda s: range(len(s)))
    latest = versions.sort_values("ver_order").groupby("trackId").tail(2)

    # For simplicity, just aggregate all release notes text per app
    latest_notes = latest.groupby("trackId")["releaseNotes"].apply(lambda x: "\n---\n".join([str(t) for t in x if t])).reset_index()
    out = apps.merge(latest_notes, on="trackId", how="left")
    return out
