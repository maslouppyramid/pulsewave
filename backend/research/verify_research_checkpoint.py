"""Read-only verification of the macro and relative strength checkpoint, including optional local inputs."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "backend/research"
MARKET = LAB / "registry/market"
CACHE = ROOT / "backend/.cache"
RS = LAB / "registry/relative_strength"
SOLO = {
    "DIR-SPY-001": "direction",
    "RISK-01": "risk",
    "MOM-01": "momentum",
    "IV-01": "iv",
    "CURVE-01": "curve",
    "CREDIT-01": "credit",
}


def check(condition, description):
    if not condition:
        raise ValueError(str(description))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def match(path, digest):
    check(sha(path.read_bytes()) == digest, path)


def verify(private=False):
    cat = read(ROOT / "docs/macro_research_catalog.json")
    ledger = [json.loads(s) for s in (MARKET / "ledger.jsonl").read_text().splitlines()]
    results = [s["result"] for s in cat["candidates"] if "result" in s]
    check(len(results) == 19 and len({s["study"] for s in results}) == 19, "Expected 19 distinct macro records")
    for rec in results:
        k = rec["study"]
        check(ledger.count(rec) == 1, k + " ledger")
        plan = read(MARKET / rec["plan"])
        result = read(MARKET / rec["result"])
        check(rec["code_revision"] == result["code_revision"] and result["evaluated_holdout"] is False, k + " scope")
        check((MARKET / rec["summary"].split("#")[0]).is_file(), k + " summary")
        if k in SOLO:
            engine = SOLO[k]
            pid = plan.pop("plan_id")
            check(sha(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()) == pid, k + " plan")
            match(ROOT / plan["spec"], plan["spec_sha256"])
            match(LAB / (engine + "_study.py"), result["engine_sha256"])
            if private:
                folder = CACHE / engine
                check(
                    sha(gzip.decompress((folder / (rec["run_id"] + ".csv.gz")).read_bytes())) == result["audit_sha256"],
                    k + " audit",
                )
                if engine == "iv":
                    for name, entry in plan["source_files"].items():
                        match(folder / (name + ".csv"), entry["sha256"])
                elif engine in ["curve", "credit"]:
                    match(folder / (k + "-input.json"), plan["input_sha256"])
                else:
                    match(CACHE / "hist20y/SPY.json", plan["input_sha256"])
            detail = result
        else:
            pid = sha((MARKET / rec["plan"]).read_bytes())
            detail = result["results"][k]
            check(rec["skill"] == detail["primary"]["skill"], k + " skill")
        check(result["plan_id"] == pid == rec["plan_id"], k + " identity")
        for field in ("run_id", "verdict"):
            check(rec[field] == detail[field], k + " " + field)
    batch = read(MARKET / "MACRO-BATCH-v1.plan.json")
    match(ROOT / "docs" / batch["spec"], batch["spec_sha256"])
    for name, v in read(MARKET / "MACRO-BATCH-v1.result.json")["hashes"].items():
        match(LAB / name, v)
    if private:
        for name, v in batch["sources"].items():
            match(CACHE / "hist20y/SPY.json" if name == "SPY" else CACHE / "batch" / name, v["sha256"])
    rs = read(RS / "RS-01.result.json")
    match(RS / "RS-01.plan.json", rs["plan_sha256"])
    match(LAB / "relative_strength_study.py", rs["engine_sha256"])
    for name, v in read(RS / "RS-01.plan.json")["sha256"].items():
        if private or ".cache" not in name:
            match(ROOT / name, v)
    check(len(rs["results"]) == 15 and not rs["evaluated_holdout"], "RS-01")
    etf = read(RS / "RS-02.result.json")
    etf_plan = RS / "RS-02.plan.json"
    match(etf_plan, etf["plan_sha256"])
    match(LAB / "industry_rotation.py", etf["engine_sha256"])
    plan = read(etf_plan)
    match(ROOT / plan["spec"], plan["spec_sha256"])
    check(etf["scores"]["n"] == 130 and etf["evaluated_holdout"] is False, "RS-02")
    if private:
        for name, row in plan["inputs"].items():
            match(CACHE / "rs02" / name, row["sha256"])
    transitions = read(RS / "RS-03.result.json")
    manifest = RS / "RS-03.plan.json"
    match(manifest, transitions["plan_sha256"])
    match(LAB / "leadership_transitions.py", transitions["engine_sha256"])
    for name, sha256 in read(manifest)["source_hashes"].items():
        if private or ".cache" not in name:
            match(ROOT / name, sha256)
    metrics = transitions["signals"]
    review = read(RS / "RS-03.review.json")
    check(set(metrics) == set(review["checks"]) == {"EARLY", "ACCEL", "FADE"}, "RS-03 tests")
    check(transitions["n_months"] == 127 and transitions["evaluated_holdout"] is False, "RS-03 scope")
    check(
        sum(s["alerts"] + s["controls"] + s["incomplete"] for s in metrics.values()) == review["observations_verified"],
        "RS-03 observations",
    )
    if private:
        match(CACHE / "rs03" / "episodes.csv", transitions["audit_sha256"])
    drivers = read(RS / "RS-04.result.json")
    spec = RS / "RS-04.plan.json"
    match(spec, drivers["plan_sha256"])
    match(LAB / "rank_drivers.py", drivers["engine_sha256"])
    for name, sha256 in read(spec)["source_hashes"].items():
        if private or ".cache" not in name:
            match(ROOT / name, sha256)
    etf = drivers["etf"]
    audit = read(RS / "RS-04.review.json")
    check(drivers["evaluated_holdout"] is False, "RS-04 scope")
    check(etf["crossings"] == audit["verified"] == metrics["EARLY"]["alerts"], "RS-04 crossings")
    check(etf["hits"] == metrics["EARLY"]["hits"], "RS-04 hits")
    for sample in [etf, drivers["earlier_49"]]:
        groups = sample["groups"]
        total = sum(groups[group]["n"] for group in ("Fresh", "Defensive", "Expiry", "Mixed"))
        check(total + sample["unmatched"] == sample["crossings"], "RS-04 group totals")
    if private:
        match(CACHE / "rs04" / "events.csv", drivers["audit_sha256"])
    fresh = read(RS / "RS-05.result.json")
    spec = RS / "RS-05.plan.json"
    match(spec, fresh["plan_sha256"])
    match(LAB / "fresh_returns.py", fresh["engine_sha256"])
    for name, sha256 in read(spec)["source_hashes"].items():
        if private or ".cache" not in name:
            match(ROOT / name, sha256)
    checked = read(RS / "RS-05.review.json")
    check(fresh["evaluated_holdout"] is False and fresh["decision"] == "INCONCLUSIVE", "RS-05 scope")
    for name, n in [("ETF", 129), ("Historical", 273), ("Bridge", 431)]:
        sample = fresh["panels"][name]
        check(sample["months"] == n and checked[name]["monthly_returns"] == n * 9, "RS-05 calendar")
        count = sum(t["events"][k]["n"] for t in sample["horizons"].values() for k in ["fresh", "other"])
        check(count == checked[name]["events"] and checked[name]["drawdowns"] == 9, "RS-05 coverage")
    alerts = fresh["panels"]["ETF"]["horizons"]["3"]["events"]["fresh"]
    check(alerts["n"] == etf["groups"]["Fresh"]["n"], "RS-05 event match")
    if private:
        for key, sha256 in fresh["audits"].items():
            match(CACHE / "rs05" / (key + ".csv"), sha256)
    stock = read(RS / "RS-06.result.json")
    spec = RS / "RS-06.plan.json"
    match(spec, stock["plan_sha256"])
    match(LAB / "stock_strength.py", stock["engine_sha256"])
    config = read(spec)
    for name, sha256 in config["source_hashes"].items():
        if private or ".cache" not in name:
            match(ROOT / name, sha256)
    splits = read(LAB / "benchmark_universe.json")["splits"]
    names = [s for g in config["groups"].values() for s in g]
    check(len(names) == len(set(names)) == 36 and set(names) <= set(splits["dev"]), "RS-06 panel")
    check(not (set(names) | set(config["groups"]) | {"SPY"}) & set(splits["holdout"]), "RS-06 boundary")
    audit = read(RS / "RS-06.review.json")
    check(stock["evaluated_holdout"] is False and list(stock["rules"]) == config["primary"], "RS-06 scope")
    for h in ("21", "63"):
        check(
            sum(r[h]["n"] + r[h]["pending"] for r in stock["rules"].values()) == audit["verified_signals"],
            "RS-06 alert coverage",
        )
    check(
        sum(t["n"] for r in stock["rules"].values() for t in r.values()) == audit["verified_outcomes"], "RS-06 outcomes"
    )
    if private:
        for key, sha256 in stock["audits"].items():
            match(CACHE / "rs06" / (key + ".csv"), sha256)
    batch = read(RS / "RS-07-09.result.json")
    spec = RS / "RS-07-09.plan.json"
    match(spec, batch["plan_sha256"])
    for filename, sha256 in read(spec)["source_hashes"].items():
        match(ROOT / filename, sha256)
    for filename, sha256 in batch["engines"].items():
        match(LAB / filename, sha256)
    watch = read(RS / "RS-10.result.json")
    match(RS / "RS-07-09.result.json", watch["parent_sha256"])
    match(ROOT / "docs/RS-10_SPEC.md", watch["spec_sha256"])
    match(LAB / "breakout_watch.py", watch["engine_sha256"])
    check(not batch["evaluated_holdout"] and not watch["evaluated_holdout"], "Closing study scope")
    verified = read(RS / "RS-07-09.review.json")
    for key in ("main", "early"):
        sample = batch[key]
        levels = sample["levels"]
        check(set(levels) == {"20", "63", "126", "252"}, "Lookbacks")
        n = sum(g["break21"]["n"] + g["break63"]["n"] + g["near_n"] + g["far_n"] for g in levels.values())
        if key == "main":
            n += sum(item["n"] for item in batch["other_alerts"].values())
        check(n == verified[key], "Event counts")
        check(levels["63"]["break21"]["n"] == watch[key]["large"]["n"] + watch[key]["small"]["n"], "Size groups")
    for name in ("rotation", "ablation"):
        table = batch[name]
        check(
            all(t["n"] * len(table["metrics"]) == verified["monthly_cells"][name] for t in table["tests"].values()),
            "Portfolio coverage",
        )
    if private:
        for key, sha256 in batch["audits"].items():
            match(CACHE / "rs07-09" / (key + ".csv"), sha256)
    print(
        "Verified 19 macro records and RS-01 through RS-10."
        + (" Private input and solo audit checks passed." if private else " Offline records only.")
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", action="store_true", help="Also verify local data and six compressed audits")
    verify(parser.parse_args().private)
