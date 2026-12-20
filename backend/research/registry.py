"""Git-tracked Champion/Challenger Research Registry for PulseWave Package 1.

Maintains immutable experiment history (`experiments.jsonl`), the currently active
Weekly & Daily production Champions (`champions.json`), strict two-stage
Dev -> Locked Holdout promotion gates, and a human-readable leaderboard & graveyard
(`EXPERIMENT_LOG.md`).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RESEARCH_DIR = Path(__file__).resolve().parent
ROOT_DIR = RESEARCH_DIR.parents[1]
REGISTRY_DIR = RESEARCH_DIR / "registry"
CHAMPIONS_PATH = REGISTRY_DIR / "champions.json"
EXPERIMENTS_PATH = REGISTRY_DIR / "experiments.jsonl"
LOG_PATH = REGISTRY_DIR / "EXPERIMENT_LOG.md"
UNIVERSE_PATH = RESEARCH_DIR / "benchmark_universe.json"
REPORT_PATH = ROOT_DIR / "backend" / ".cache" / "benchmark20y" / "_benchmark_report.json"

MIN_FREQ_RATIO = 0.60
MIN_DECADE_PF = 1.15

R1_LONG_VERDICTS: dict[tuple[str, str], tuple[str, str]] = {
    ("E0_Baseline", "weekly"): ("BASELINE_V0", "Unfiltered Echo baseline (strong broad-market PF 2.33 on 179 unseen Set B)"),
    ("E0_Baseline", "daily"): ("BASELINE_V0", "Unfiltered Echo baseline (PF 1.81 on 179 unseen Set B)"),
    ("E1_BuyStop_1b", "weekly"): ("REJECTED_ON_SETB", "Next-bar 1b buy-stop trimmed Weekly PF 2.33 -> 2.23 and cSh +1.92 -> +1.69"),
    ("E1_BuyStop_1b", "daily"): ("PROMOTED_TO_V1", "Core Daily v1.0 execution rule: lifts Set B Win% 59.6 -> 60.2%, PF 1.81 -> 1.85, Bear PF 1.09 -> 1.20"),
    ("E2_BuyStop_3b", "weekly"): ("REJECTED_ON_SETB", "3b buy-stop diluted Weekly PF 2.33 -> 2.16"),
    ("E2_BuyStop_3b", "daily"): ("REJECTED_DOMINATED", "Dominated by 1-bar buy-stop (PF 1.82 vs 1.85)"),
    ("E3_HTF_Lock", "weekly"): ("ADVISORY_ONLY", "Lifted Weekly PF 2.33 -> 2.37 but Bear PF dropped 1.31 -> 1.04; kept advisory"),
    ("E3_HTF_Lock", "daily"): ("ADVISORY_ONLY", "Set B PF 1.86, but hard-blocking hurt live 74-watchlist V-bottom recoveries (PF 1.41); kept advisory in Trade Plan"),
    ("E4_Mansfield_RS", "weekly"): ("REJECTED_GRAVEYARD", "Hurt Weekly Win% (62.8 -> 62.2%), PF (2.33 -> 2.20), and cut trade count 33%"),
    ("E4_Mansfield_RS", "daily"): ("REJECTED_GRAVEYARD", "Hurt Daily Win% (59.6 -> 58.6%) and PF (1.81 -> 1.78)"),
    ("E5_Rising_200SMA", "weekly"): ("ADVISORY_CANDIDATE", "Set B Weekly PF 2.45 (Win 63.4%, Inv 11.7%), cuts n by 16%"),
    ("E5_Rising_200SMA", "daily"): ("INCONCLUSIVE", "Set B PF 1.85 (+0.04) but cSh +1.48 vs +1.54"),
    ("E6a_EWO_Struct_All", "weekly"): ("ADVISORY_SUPERSEDED", "Strong cSh +1.97 & Inv 11.4%, superseded on Weekly by targeted W4 EWO gate"),
    ("E6a_EWO_Struct_All", "daily"): ("REJECTED_ON_SETB", "Hurt Daily AvgR (+0.159 -> +0.140) and PF (1.81 -> 1.80)"),
    ("E6b_EWO_Struct_W4Only", "weekly"): ("PROMOTED_TO_V1", "Core Weekly v1.0 W4 gate: lifts W4 Win% 59.2 -> 62.8%, PF 2.31 -> 2.47, Inv 24.6 -> 16.6%"),
    ("E6b_EWO_Struct_W4Only", "daily"): ("INCONCLUSIVE", "Lifted Daily W4 PF 1.85 -> 1.93; queued as optional follow-up"),
    ("E6c_W4_Baseline", "weekly"): ("REFERENCE_SLICE", "Wave 4 Support Hold baseline slice"),
    ("E6c_W4_Baseline", "daily"): ("REFERENCE_SLICE", "Wave 4 Support Hold baseline slice"),
    ("E7_Alternation_Time", "weekly"): ("REJECTED_GRAVEYARD", "Hurt Weekly Win% (62.8 -> 61.6%), PF (2.33 -> 2.19), and raised Inv 14.0 -> 17.0%"),
    ("E7_Alternation_Time", "daily"): ("REJECTED_GRAVEYARD", "Hurt Daily Win% (59.6 -> 58.7%) and PF (1.81 -> 1.75)"),
    ("E8_Channel_W2_Break", "weekly"): ("REJECTED_GRAVEYARD", "Blocked 68% of Weekly W2 Reversing winners; Set B PF dropped 2.33 -> 2.27"),
    ("E8_Channel_W2_Break", "daily"): ("REJECTED_GRAVEYARD", "Good on Set A (PF 2.09) but degraded Set B PF 1.81 -> 1.80"),
    ("E9a_W3_POR_Open", "weekly"): ("PROMOTED_TO_V1", "Core Weekly v1.0 additive setup: 70.3% Win / 3.34 PF standalone when layered atop pullbacks"),
    ("E9a_W3_POR_Open", "daily"): ("REJECTED_ON_SETB", "Daily W3 POR lagged baseline (PF 1.69, cSh +0.62)"),
    ("E9a_W3_POR_BuyStop3b", "weekly"): ("REFERENCE_SLICE", "W3 POR 3-bar buy-stop variant"),
    ("E9a_W3_POR_BuyStop3b", "daily"): ("REJECTED_ON_SETB", "Daily W3 POR 3b buy-stop lagged baseline (PF 1.67)"),
    ("E9b_Pullbacks_BS3b_Plus_POR", "weekly"): ("REJECTED_DOMINATED", "Dominated because BS3b weakened pullbacks vs next-open"),
    ("E9b_Pullbacks_BS3b_Plus_POR", "daily"): ("REJECTED_ON_SETB", "Daily BS3b + POR matched baseline PF 1.81"),
    ("E10a_Eq_W4_Target_W4Only", "weekly"): ("REJECTED_GRAVEYARD", "W4 equality target cap lowered AvgR (+0.376 -> +0.361) and PF (2.31 -> 2.25)"),
    ("E10a_Eq_W4_Target_W4Only", "daily"): ("REJECTED_GRAVEYARD", "W4 equality target cap lowered Daily W4 AvgR (+0.245 -> +0.227) and PF (1.85 -> 1.79)"),
    ("E10b_Eq_W4_Target_All", "weekly"): ("INCONCLUSIVE", "Neutral PF 2.33, slightly lower AvgRet"),
    ("E10b_Eq_W4_Target_All", "daily"): ("REJECTED_ON_SETB", "Lowered Daily PF 1.81 -> 1.79 and AvgRet +3.18 -> +3.10%"),
    ("E11_Exit_33pct_1.5R_CloseBE", "weekly"): ("PROMOTED_TO_V1", "Core v1.0 exit rule: lifts Weekly Win% 62.8 -> 64.0%, PF 2.33 -> 2.36, zero signal loss"),
    ("E11_Exit_33pct_1.5R_CloseBE", "daily"): ("PROMOTED_TO_V1", "Core v1.0 exit rule: lifts Daily Win% 59.6 -> 60.4%, Inv 13.6 -> 12.9%, zero signal loss"),
    ("E12_Miner_SwingLow_Stop_BS3b", "weekly"): ("REJECTED_GRAVEYARD", "Catastrophic whipsaw: Inv surged to 46.9%, Win% fell to 49.0%, PF collapsed to 1.68"),
    ("E12_Miner_SwingLow_Stop_BS3b", "daily"): ("REJECTED_GRAVEYARD", "Catastrophic whipsaw: Inv surged to 58.2%, Win% fell to 40.3%, PF collapsed to 1.34"),
    ("E13a_Combo_Bal_PureEntry", "weekly"): ("REJECTED_OVERFIT", "Overfitted Set A (PF 2.78); Set B underperformed baseline (PF 2.07 vs 2.33)"),
    ("E13a_Combo_Bal_PureEntry", "daily"): ("REJECTED_OVERFIT", "Improved Set B Bear PF (1.35) but halved trade count & cut live 74-watchlist PF to 1.41"),
    ("E13b_Combo_Bal_PlusExit", "weekly"): ("REJECTED_OVERFIT", "Overfitted Set A (PF 2.70); Set B degraded (PF 2.09 vs 2.33, Bear PF 0.93)"),
    ("E13b_Combo_Bal_PlusExit", "daily"): ("REJECTED_OVERFIT", "Cut Set B n by 59% & hurt live watchlist PF (1.41 vs 1.79 v1.0)"),
    ("E13c_Combo_Bal_BS1b_Pure", "weekly"): ("REJECTED_OVERFIT", "Overfitted Set A (PF 2.92); Set B degraded (PF 2.12 vs 2.33)"),
    ("E13c_Combo_Bal_BS1b_Pure", "daily"): ("REJECTED_OVERFIT", "Cut Set B n by 63%; abandoned for production Daily after watchlist PF regression"),
    ("E13d_Combo_Bal_PlusPOR_BS3b", "weekly"): ("REJECTED_OVERFIT", "Overfitted Set A (PF 2.71); Set B degraded (PF 2.10 vs 2.33)"),
    ("E13d_Combo_Bal_PlusPOR_BS3b", "daily"): ("REJECTED_OVERFIT", "Cut Set B n by 57%; dominated by simpler v1.0 rules"),
    ("E14a_HiConv_BS3b_Pure", "weekly"): ("REJECTED_OVERFIT", "Severe Set A overfit (PF 2.87 -> Set B 1.97)"),
    ("E14a_HiConv_BS3b_Pure", "daily"): ("REJECTED_OVERFIT", "Cut Set B n by 72%; cSh collapsed +1.54 -> +0.97"),
    ("E14b_HiConv_BS1b_Pure", "weekly"): ("REJECTED_OVERFIT", "Worst Set A overfit (PF 3.03 -> Set B 2.03, Bear PF < 1.0)"),
    ("E14b_HiConv_BS1b_Pure", "daily"): ("REJECTED_OVERFIT", "Cut Set B n by 75%; cSh dropped +1.54 -> +1.12"),
    ("E14c_HiConv_BS1b_PlusExit", "weekly"): ("REJECTED_OVERFIT", "Overfitted Set A (PF 2.93 -> Set B 2.05)"),
    ("E14c_HiConv_BS1b_PlusExit", "daily"): ("REJECTED_OVERFIT", "Cut Set B n by 75%; PF fell 1.81 -> 1.76"),
}

R1_WARN_VERDICTS: dict[str, tuple[str, str]] = {
    "W0_Baseline": ("BASELINE_V0", "Unfiltered bearish Wave 5 Exhaustion & Wave B Trap alerts"),
    "W1_Plus_EWO_Div_Ge3": ("REJECTED_GRAVEYARD", "Adding EWO divergence into >=3 score inflated noisy warnings"),
    "W2_Plus_24TL_Ge3": ("REJECTED_GRAVEYARD", "Adding 2-4 TL break into >=3 score added noise"),
    "W3_Plus_Both_Ge3": ("REJECTED_GRAVEYARD", "Adding both checks without gating increased spam"),
    "W4_Strict_W5_Confirmed": ("PROMOTED_TO_V1", "Core v1.0 warning filter: cuts W5 noise ~45% and lifts Set B accuracy on both W & D"),
}


def load_universe_splits(path: Path = UNIVERSE_PATH) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if "splits" not in data:
        raise ValueError(f"Missing frozen splits in {path}")
    return data["splits"]


def load_champions(path: Path = CHAMPIONS_PATH) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_champions(data: dict[str, Any], path: Path = CHAMPIONS_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_experiments(path: Path = EXPERIMENTS_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def record_experiment(
    entry: dict[str, Any],
    *,
    overwrite: bool = False,
    path: Path = EXPERIMENTS_PATH,
) -> None:
    if "exp_id" not in entry or "timeframe" not in entry:
        raise ValueError("Experiment entry must contain 'exp_id' and 'timeframe'")
    key = (str(entry["exp_id"]), str(entry["timeframe"]))
    path.parent.mkdir(parents=True, exist_ok=True)

    existing = load_experiments(path)
    idx_map = {(str(r["exp_id"]), str(r["timeframe"])): i for i, r in enumerate(existing)}

    payload = dict(entry)
    payload.setdefault("recorded_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))

    if key in idx_map:
        if not overwrite:
            raise ValueError(f"Duplicate experiment key {key}; pass overwrite=True to replace")
        existing[idx_map[key]] = payload
        tmp = path.with_suffix(".jsonl.tmp")
        tmp.write_text("".join(json.dumps(r) + "\n" for r in existing), encoding="utf-8")
        tmp.replace(path)
    else:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")


def _fnum(val: Any, default: float = 0.0) -> float:
    return float(val) if val is not None else default


def check_dev_gate(
    champ_dev: dict[str, Any],
    cand_dev: dict[str, Any],
    cand_dev_is: dict[str, Any],
    cand_dev_oos: dict[str, Any],
    champ_dev_bear: dict[str, Any],
    cand_dev_bear: dict[str, Any],
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    champ_n = int(champ_dev.get("n") or 0)
    cand_n = int(cand_dev.get("n") or 0)
    if champ_n <= 0 or cand_n < MIN_FREQ_RATIO * champ_n:
        reasons.append(f"n={cand_n} < 60% of Champion n={champ_n}")

    is_n = int(cand_dev_is.get("n") or 0)
    oos_n = int(cand_dev_oos.get("n") or 0)
    is_pf = _fnum(cand_dev_is.get("pf"), 0.0)
    oos_pf = _fnum(cand_dev_oos.get("pf"), 0.0)
    if is_n <= 0 or is_pf < MIN_DECADE_PF:
        reasons.append(f"2006-16 PF={is_pf:.2f} (n={is_n}) < {MIN_DECADE_PF:.2f}")
    if oos_n <= 0 or oos_pf < MIN_DECADE_PF:
        reasons.append(f"2017-26 PF={oos_pf:.2f} (n={oos_n}) < {MIN_DECADE_PF:.2f}")

    c_pf = _fnum(cand_dev.get("pf"), 0.0)
    b_pf = _fnum(champ_dev.get("pf"), 0.0)
    c_csh = cand_dev.get("cohort_sharpe")
    b_csh = champ_dev.get("cohort_sharpe")
    c_bear_pf = _fnum(cand_dev_bear.get("pf"), 0.0)
    b_bear_pf = _fnum(champ_dev_bear.get("pf"), 0.0)

    if c_csh is None or b_csh is None:
        reasons.append("Missing cohort_sharpe on Dev")
        lift_ok = False
    else:
        c_csh_f = float(c_csh)
        b_csh_f = float(b_csh)
        rule1 = (c_pf >= b_pf + 0.05) and (c_csh_f >= b_csh_f - 0.05)
        rule2 = (c_csh_f >= b_csh_f + 0.08) and (c_pf >= b_pf - 0.02)
        rule3 = (c_bear_pf >= b_bear_pf + 0.15) and (c_pf >= b_pf) and (c_csh_f >= b_csh_f - 0.05)
        lift_ok = rule1 or rule2 or rule3
        if not lift_ok:
            reasons.append(
                f"No meaningful lift on Dev (PF {c_pf:.2f} vs {b_pf:.2f}, cSh {c_csh_f:+.2f} vs {b_csh_f:+.2f}, Bear PF {c_bear_pf:.2f} vs {b_bear_pf:.2f})"
            )

    passed = len(reasons) == 0
    if passed:
        reasons = [
            f"PASS Dev (PF {c_pf:.2f} vs {b_pf:.2f}, cSh {float(c_csh):+.2f} vs {float(b_csh):+.2f}, Bear PF {c_bear_pf:.2f} vs {b_bear_pf:.2f})"
        ]
    return passed, reasons


def check_holdout_gate(
    champ_ho: dict[str, Any],
    cand_ho: dict[str, Any],
    cand_ho_is: dict[str, Any],
    cand_ho_oos: dict[str, Any],
    champ_ho_bear: dict[str, Any],
    cand_ho_bear: dict[str, Any],
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    champ_n = int(champ_ho.get("n") or 0)
    cand_n = int(cand_ho.get("n") or 0)
    if champ_n <= 0 or cand_n < MIN_FREQ_RATIO * champ_n:
        reasons.append(f"Holdout n={cand_n} < 60% of Champion n={champ_n}")

    is_n = int(cand_ho_is.get("n") or 0)
    oos_n = int(cand_ho_oos.get("n") or 0)
    is_pf = _fnum(cand_ho_is.get("pf"), 0.0)
    oos_pf = _fnum(cand_ho_oos.get("pf"), 0.0)
    if is_n <= 0 or is_pf < MIN_DECADE_PF:
        reasons.append(f"Holdout 2006-16 PF={is_pf:.2f} (n={is_n}) < {MIN_DECADE_PF:.2f}")
    if oos_n <= 0 or oos_pf < MIN_DECADE_PF:
        reasons.append(f"Holdout 2017-26 PF={oos_pf:.2f} (n={oos_n}) < {MIN_DECADE_PF:.2f}")

    c_bear_pf = _fnum(cand_ho_bear.get("pf"), 0.0)
    b_bear_pf = _fnum(champ_ho_bear.get("pf"), 0.0)
    if int(cand_ho_bear.get("n") or 0) <= 0 or c_bear_pf < b_bear_pf - 0.05:
        reasons.append(f"Holdout Bear PF regression: {c_bear_pf:.2f} vs Champion {b_bear_pf:.2f}")

    c_pf = _fnum(cand_ho.get("pf"), 0.0)
    b_pf = _fnum(champ_ho.get("pf"), 0.0)
    c_csh = cand_ho.get("cohort_sharpe")
    b_csh = champ_ho.get("cohort_sharpe")
    c_avgr = _fnum(cand_ho.get("avg_r"), 0.0)
    b_avgr = _fnum(champ_ho.get("avg_r"), 0.0)

    if c_csh is None or b_csh is None:
        reasons.append("Missing cohort_sharpe on Holdout")
    else:
        c_csh_f = float(c_csh)
        b_csh_f = float(b_csh)
        strict_beat = (c_pf > b_pf) and (c_csh_f >= b_csh_f)
        strong_pf_beat = (
            (c_pf >= b_pf + 0.05)
            and (c_csh_f >= b_csh_f - 0.05)
            and ((c_avgr > b_avgr) or (c_bear_pf > b_bear_pf))
        )
        if not (strict_beat or strong_pf_beat):
            reasons.append(
                f"Did not beat Champion on Holdout (PF {c_pf:.2f} vs {b_pf:.2f}, cSh {c_csh_f:+.2f} vs {b_csh_f:+.2f}, AvgR {c_avgr:+.3f} vs {b_avgr:+.3f})"
            )

    passed = len(reasons) == 0
    if passed:
        reasons = [
            f"CANDIDATE_PASS Holdout (PF {c_pf:.2f} vs {b_pf:.2f}, cSh {float(c_csh):+.2f} vs {float(b_csh):+.2f}, Bear PF {c_bear_pf:.2f})"
        ]
    return passed, reasons


def evaluate_promotion_gate(
    champ_metrics: dict[str, Any],
    cand_metrics: dict[str, Any],
    split_name: str,
) -> tuple[bool, list[str]]:
    """Evaluate 'dev' or 'holdout' promotion gate from split result bundles."""
    if split_name not in ("dev", "holdout"):
        raise ValueError(f"Unsupported split_name={split_name!r}; expected 'dev' or 'holdout'")

    # Support either full bundle ({all, is_2006_2016, oos_2017_2026, bear_crash})
    # or flat split dict ({"dev": ..., "dev_is": ...} / {"holdout": ..., "holdout_is": ...})
    if "all" in champ_metrics and "all" in cand_metrics:
        fn = check_dev_gate if split_name == "dev" else check_holdout_gate
        return fn(
            champ_metrics["all"],
            cand_metrics["all"],
            cand_metrics["is_2006_2016"],
            cand_metrics["oos_2017_2026"],
            champ_metrics["bear_crash"],
            cand_metrics["bear_crash"],
        )

    is_key = f"{split_name}_is"
    oos_key = f"{split_name}_oos"
    bear_key = f"{split_name}_bear"
    fn = check_dev_gate if split_name == "dev" else check_holdout_gate
    return fn(
        champ_metrics[split_name],
        cand_metrics[split_name],
        cand_metrics[is_key],
        cand_metrics[oos_key],
        champ_metrics[bear_key],
        cand_metrics[bear_key],
    )


def backfill_round1_history(
    report_path: Path = REPORT_PATH,
    *,
    overwrite: bool = True,
    path: Path = EXPERIMENTS_PATH,
) -> int:
    if not report_path.exists():
        raise FileNotFoundError(f"Missing Round 1 benchmark report at {report_path}")
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    count = 0

    for tf in ("weekly", "daily"):
        ra = rep["set_a"].get(tf, {})
        rb = rep["set_b"].get(tf, {})
        for orig_id, b_data in rb.items():
            verdict, note = R1_LONG_VERDICTS.get((orig_id, tf), ("LOGGED", "Round 1 long signal benchmark"))
            a_data = ra.get(orig_id, {})
            entry = {
                "exp_id": f"R1_{orig_id}",
                "round": 1,
                "track": "Round 1 · Trade Lab",
                "timeframe": tf,
                "parent_champion": "v0.0",
                "hypothesis": orig_id,
                "params": {"legacy_experiment": orig_id},
                "evaluated_holdout": False,
                "verdict": verdict,
                "notes": note,
                "set_a": a_data.get("all"),
                "set_b_all": b_data.get("all"),
                "set_b_is": b_data.get("is_2006_2016"),
                "set_b_oos": b_data.get("oos_2017_2026"),
                "set_b_bear": b_data.get("bear_crash"),
                "dev": None,
                "holdout": None,
            }
            record_experiment(entry, overwrite=overwrite, path=path)
            count += 1

        wa = rep.get("warnings_set_a", {}).get(tf, {})
        wb = rep.get("warnings_set_b", {}).get(tf, {})
        for wid, w_data in wb.items():
            verdict, note = R1_WARN_VERDICTS.get(wid, ("LOGGED", "Round 1 warning benchmark"))
            entry = {
                "exp_id": f"R1_{wid}",
                "round": 1,
                "track": "Round 1 · Warnings Lab (E15)",
                "timeframe": tf,
                "parent_champion": "v0.0",
                "hypothesis": wid,
                "params": {"legacy_warning_experiment": wid},
                "evaluated_holdout": False,
                "verdict": verdict,
                "notes": note,
                "set_a": wa.get(wid),
                "set_b_all": w_data,
                "dev": None,
                "holdout": None,
            }
            record_experiment(entry, overwrite=overwrite, path=path)
            count += 1

    return count


def _fmt_num(val: Any, fmt: str, suffix: str = "") -> str:
    if val is None:
        return "n/a"
    return f"{format(float(val), fmt)}{suffix}"


def _fmt_row_metrics(m: dict[str, Any] | None) -> str:
    if not m or not m.get("n"):
        return "`n=0`"
    return (
        f"n={m['n']} · Win {_fmt_num(m.get('win_rate'), '.1f', '%')} · "
        f"Ret {_fmt_num(m.get('avg_ret'), '+.2f', '%')} · R {_fmt_num(m.get('avg_r'), '+.3f')} · "
        f"PF **{_fmt_num(m.get('pf'), '.2f')}** · Inv {_fmt_num(m.get('inv_pct'), '.1f', '%')} · "
        f"cSh {_fmt_num(m.get('cohort_sharpe'), '+.2f')}"
    )


def render_experiment_log(
    champions_path: Path = CHAMPIONS_PATH,
    experiments_path: Path = EXPERIMENTS_PATH,
    out_path: Path = LOG_PATH,
) -> str:
    champions = load_champions(champions_path)
    experiments = load_experiments(experiments_path)

    lines: list[str] = [
        "# PulseWave Package 1 — Research Experiment Ledger & Leaderboard",
        "",
        "Git-tracked Champion/Challenger governance ledger protecting production Package 1 (`backend/packages/`) from curve-fitting or regression.",
        "",
        "- **Data Architecture:** Set A Watchlist (`32` tickers) | Set B Research Dev Split (`90` stratified tickers) | Set B Locked Holdout Vault (`89` stratified tickers, never tuned on).",
        "- **Rule:** New ideas run strictly in `backend/research/challenger_lab.py`. A Challenger is only tested on the Locked Holdout Vault if it clears the Dev Gate first.",
        "",
        "---",
        "",
        "## 1. Active Production Champions",
        "",
    ]

    if champions:
        lines.extend([
            "| Timeframe | Version | Tag / Commit | Rule Profile | Dev (`90`) | Locked Holdout (`89`) | Holdout Bear PF | Holdout Decades (`IS / OOS PF`) |",
            "|---|---|---|---|---|---|---|---|",
        ])
        for tf in ("weekly", "daily"):
            ch = champions.get(tf)
            if not ch:
                continue
            dev_m = ch.get("dev") or {}
            ho_m = ch.get("holdout") or {}
            ho_bear = ch.get("holdout_bear") or {}
            ho_is = ch.get("holdout_is") or {}
            ho_oos = ch.get("holdout_oos") or {}
            lines.append(
                f"| **{tf.capitalize()}** | `{ch['version']}` | `{ch['git_tag']}` (`{ch['commit'][:7]}`) | {ch['strategy_name']} | "
                f"{dev_m.get('n', 0)} / `{_fmt_num(dev_m.get('win_rate'), '.1f', '%')}` / PF `{_fmt_num(dev_m.get('pf'), '.2f')}` / cSh `{_fmt_num(dev_m.get('cohort_sharpe'), '+.2f')}` | "
                f"{ho_m.get('n', 0)} / `{_fmt_num(ho_m.get('win_rate'), '.1f', '%')}` / PF `{_fmt_num(ho_m.get('pf'), '.2f')}` / cSh `{_fmt_num(ho_m.get('cohort_sharpe'), '+.2f')}` | "
                f"`{_fmt_num(ho_bear.get('pf'), '.2f')}` (`n={ho_bear.get('n', 0)}`) | "
                f"`{_fmt_num(ho_is.get('pf'), '.2f')}` / `{_fmt_num(ho_oos.get('pf'), '.2f')}` |"
            )
        if champions.get("weekly", {}).get("warning_source"):
            lines.append("")
            lines.append(
                f"Warnings on both timeframes use `{champions['weekly']['warning_source']}`. "
                "Long metrics come from the verified source experiments. See §3C for warning results."
            )
        lines.append("")
    else:
        lines.append("_No champions initialized yet._\n")

    lines.extend([
        "---",
        "",
        "## 2. Promotion Gate Criteria",
        "",
        "1. **Frequency Floor:** Retain `>= 60%` of active Champion trade count.",
        "2. **Two-Decade Consistency:** `PF >= 1.15` on both `2006–2016` and `2017–2026`.",
        "3. **Dev Lift Bar:** Beat Champion on `PF >= +0.05` (with `cSh >= -0.05`), OR `cSh >= +0.08` (with `PF >= -0.02`), OR Bear PF `>= +0.15` (with non-negative PF delta).",
        "4. **Locked Holdout Vault Bar:** Only Dev passers touch Holdout. Must keep Bear `PF >= Champion - 0.05` AND achieve `Holdout PF > Champion` with `cSh >= Champion` (or `PF >= +0.05` with `cSh >= -0.05` and higher `AvgR` or `Bear PF`).",
        "",
    ])

    r3_long = [e for e in experiments if e.get("round") == 3 and e.get("verdict") != "ACTIVE_CHAMPION"
               and "Warnings" not in str(e.get("track", ""))]
    r3_warn = [e for e in experiments if e.get("round") == 3 and "Warnings" in str(e.get("track", ""))]
    has_r3 = bool(r3_long or r3_warn)
    r2_sec_num = 4 if has_r3 else 3
    r1_sec_num = 5 if has_r3 else 4

    rank_map = {
        "ACTIVE_CHAMPION": 0,
        "PROMOTED_TO_V1_2": 1,
        "PROMOTED_TO_V1_1": 1,
        "CANDIDATE_PASS": 2,
        "SUPERSEDED_CHAMPION": 3,
    }

    def _sort_key(row: dict[str, Any]) -> tuple[int, float, float]:
        verdict = str(row.get("verdict") or "")
        is_champ = rank_map.get(verdict, 4)
        dm = row.get("dev") or {}
        return (is_champ, -_fnum(dm.get("pf"), 0.0), -_fnum(dm.get("cohort_sharpe"), -9.0))

    def _append_table(rows_subset: list[dict[str, Any]]) -> None:
        lines.extend([
            "| ID | Track | Dev n | Dev Win% | Dev AvgRet | Dev AvgR | Dev PF | Dev Inv% | Dev cSh | Dev Bear PF | Verdict | Holdout Summary |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
        ])
        for row in rows_subset:
            dm = row.get("dev") or {}
            db = row.get("dev_bear") or {}
            ho = row.get("holdout") if row.get("evaluated_holdout") else None
            ho_bear = row.get("holdout_bear") or {}
            ho_str = (
                f"PF `{_fmt_num(ho.get('pf'), '.2f')}`, cSh `{_fmt_num(ho.get('cohort_sharpe'), '+.2f')}`, "
                f"Win `{_fmt_num(ho.get('win_rate'), '.1f', '%')}`, Bear PF `{_fmt_num(ho_bear.get('pf'), '.2f')}`, `n={ho.get('n', 0)}`"
                if ho
                else "— *(blocked at Dev)*"
            )
            track_lbl = str(row.get("track", "")).replace("|", "/")
            lines.append(
                f"| `{row['exp_id']}` | {track_lbl} | {dm.get('n', 0)} | {_fmt_num(dm.get('win_rate'), '.1f', '%')} | "
                f"{_fmt_num(dm.get('avg_ret'), '+.2f', '%')} | {_fmt_num(dm.get('avg_r'), '+.3f')} | **{_fmt_num(dm.get('pf'), '.2f')}** | "
                f"{_fmt_num(dm.get('inv_pct'), '.1f', '%')} | {_fmt_num(dm.get('cohort_sharpe'), '+.2f')} | {_fmt_num(db.get('pf'), '.2f')} | "
                f"**{row.get('verdict', '')}** | {ho_str} |"
            )
        lines.append("")

    if has_r3:
        lines.extend([
            "---",
            "",
            "## 3. Round 3 Challengers (Wave 3: Tracks 5–6 vs Champion v1.1)",
            "",
        ])
        r3_track_order = [
            "Track 5 · Cross-Principle Confluence",
            "Track 6 · Execution & Adaptive Exits",
            "Wave 3 · T5 + T6 Combo",
        ]
        for tf in ("weekly", "daily"):
            tf_rows = [e for e in r3_long if e.get("timeframe") == tf]
            lines.append(f"### 3{'A' if tf == 'weekly' else 'B'}. {tf.capitalize()} Challengers (vs Champion v1.1)")
            lines.append("")
            if not tf_rows:
                lines.append("_No Round 3 long challengers logged yet._\n")
                continue

            champ_baseline = [
                e for e in experiments
                if e.get("timeframe") == tf and e.get("verdict") == "ACTIVE_CHAMPION"
            ]
            leaders = champ_baseline + [
                r for r in tf_rows
                if r.get("verdict") in ("PROMOTED_TO_V1_2", "CANDIDATE_PASS")
            ]
            if leaders:
                lines.append(f"**{tf.capitalize()} Leaderboard (Active Champion & Wave 3 Holdout Passers):**")
                lines.append("")
                _append_table(sorted(leaders, key=_sort_key))

            seen_tracks = list(
                dict.fromkeys(
                    [t for t in r3_track_order if any(r.get("track") == t for r in tf_rows)]
                    + [str(r.get("track", "")) for r in tf_rows]
                )
            )
            for trk in seen_tracks:
                sub_rows = sorted([r for r in tf_rows if r.get("track") == trk], key=_sort_key)
                if not sub_rows:
                    continue
                lines.append(f"#### {tf.capitalize()} — {trk}")
                lines.append("")
                _append_table(sub_rows)

            ho_passers = [
                row for row in sorted(tf_rows, key=_sort_key)
                if row.get("evaluated_holdout") and row.get("holdout")
            ]
            if ho_passers:
                lines.append(f"**{tf.capitalize()} Locked Holdout Vault Evaluation (`89` Tickers):**")
                lines.append("")
                for row in ho_passers:
                    reason_txt = "; ".join(row.get("holdout_reasons") or []).replace("|", "/")
                    lines.append(
                        f"- `{row['exp_id']}` -> **{row['verdict']}** | {_fmt_row_metrics(row.get('holdout'))} | Bear: `{_fmt_num((row.get('holdout_bear') or {}).get('pf'), '.2f')}` | {reason_txt}"
                    )
                lines.append("")

        if r3_warn:
            lines.extend([
                "### 3C. Track 6B · Warnings Lab v2 (Dev 90 -> Holdout 89)",
                "",
                "| ID | TF | Dev n | Dev Acc% | Dev Drop | Dev W5 Acc | Dev WB Acc | Verdict | Holdout Summary |",
                "|---|---|---:|---:|---:|---:|---:|---|---|",
            ])
            for row in r3_warn:
                dm = row.get("dev") or {}
                ho = row.get("holdout") if row.get("evaluated_holdout") else None
                ho_str = (
                    f"Acc `{_fmt_num(ho.get('acc_pct'), '.1f', '%')}`, Drop `-{_fmt_num(ho.get('avg_max_drop'), '.1f', '%')}`, "
                    f"W5 `{_fmt_num(ho.get('w5_acc_pct'), '.1f', '%')}`, WB `{_fmt_num(ho.get('wb_acc_pct'), '.1f', '%')}`, `n={ho.get('n', 0)}`"
                    if ho
                    else "— *(blocked at Dev)*"
                )
                lines.append(
                    f"| `{row['exp_id']}` | `{row['timeframe']}` | {dm.get('n', 0)} | {_fmt_num(dm.get('acc_pct'), '.1f', '%')} | "
                    f"-{_fmt_num(dm.get('avg_max_drop'), '.1f', '%')} | {_fmt_num(dm.get('w5_acc_pct'), '.1f', '%')} | "
                    f"{_fmt_num(dm.get('wb_acc_pct'), '.1f', '%')} | **{row.get('verdict', '')}** | {ho_str} |"
                )
            lines.append("")

    lines.extend([
        "---",
        "",
        f"## {r2_sec_num}. Round 2 Challengers (Tracks 1–4 — Dev Leaderboard & Holdout Vault Verdicts)",
        "",
    ])

    track_order = [
        "Champion v1.1",
        "Champion v1.0",
        "Track 1 · Exit/Risk",
        "Track 2 · Wave/Pivots",
        "Track 3 · Oscillators/Scorecard",
        "Track 4 · Regime/Vol",
        "Track 1 + Track 4 Combo",
        "Wave 2 + Wave 1 Combo",
    ]
    r2 = [e for e in experiments if e.get("round") == 2]
    r2_sec_letter_prefix = str(r2_sec_num)
    for tf in ("weekly", "daily"):
        tf_rows = [e for e in r2 if e.get("timeframe") == tf]
        lines.append(f"### {r2_sec_letter_prefix}{'A' if tf == 'weekly' else 'B'}. {tf.capitalize()} Challengers")
        lines.append("")
        if not tf_rows:
            lines.append("_No Round 2 challengers logged yet._\n")
            continue

        leaders = [
            r for r in tf_rows
            if r.get("verdict") in ("ACTIVE_CHAMPION", "PROMOTED_TO_V1_1", "CANDIDATE_PASS", "SUPERSEDED_CHAMPION")
        ]
        if leaders:
            lines.append(f"**{tf.capitalize()} Leaderboard (Round 2 Champions & Holdout Passers):**")
            lines.append("")
            _append_table(sorted(leaders, key=_sort_key))

        seen_tracks = list(dict.fromkeys([t for t in track_order if any(r.get("track") == t for r in tf_rows)] + [str(r.get("track", "")) for r in tf_rows]))
        for trk in seen_tracks:
            if trk in ("Champion v1.0", "Champion v1.1"):
                continue
            sub_rows = sorted([r for r in tf_rows if r.get("track") == trk], key=_sort_key)
            if not sub_rows:
                continue
            lines.append(f"#### {tf.capitalize()} — {trk}")
            lines.append("")
            _append_table(sub_rows)

        ho_passers = [row for row in sorted(tf_rows, key=_sort_key) if row.get("evaluated_holdout")]
        if ho_passers:
            lines.append(f"**{tf.capitalize()} Locked Holdout Vault Evaluation (`89` Tickers):**")
            lines.append("")
            for row in ho_passers:
                reason_txt = "; ".join(row.get("holdout_reasons") or []).replace("|", "/")
                lines.append(
                    f"- `{row['exp_id']}` -> **{row['verdict']}** | {_fmt_row_metrics(row.get('holdout'))} | Bear: `{_fmt_num((row.get('holdout_bear') or {}).get('pf'), '.2f')}` | {reason_txt}"
                )
            lines.append("")

    lines.extend([
        "---",
        "",
        f"## {r1_sec_num}. Round 1 Historical Ledger & Graveyard of Rejected Ideas",
        "",
        "_Backfilled from the initial 211-ticker benchmark (`E0`–`E15`, `W0`–`W4`). Avoid repeating rejected rules labeled `REJECTED_GRAVEYARD` or `REJECTED_OVERFIT`._",
        "",
    ])

    r1_long = [e for e in experiments if e.get("round") == 1 and "Warnings" not in str(e.get("track", ""))]
    if r1_long:
        lines.extend([
            "| ID | TF | Set B (`179`) Performance | Verdict | Lesson / Notes |",
            "|---|---|---|---|---|",
        ])
        for row in r1_long:
            lines.append(
                f"| `{row['exp_id']}` | `{row['timeframe']}` | {_fmt_row_metrics(row.get('set_b_all'))} | `{row.get('verdict')}` | {row.get('notes', '')} |"
            )
        lines.append("")

    r1_warn = [e for e in experiments if e.get("round") == 1 and "Warnings" in str(e.get("track", ""))]
    if r1_warn:
        lines.extend([
            "### Round 1 Warnings Lab (`E15`)",
            "",
            "| ID | TF | n | Acc% | Avg Drop Avoided | W5 Acc% | WB Acc% | Verdict |",
            "|---|---|---:|---:|---:|---:|---:|---|",
        ])
        for row in r1_warn:
            m = row.get("set_b_all") or {}
            lines.append(
                f"| `{row['exp_id']}` | `{row['timeframe']}` | {m.get('n', 0)} | {_fmt_num(m.get('acc_pct'), '.1f', '%')} | "
                f"-{_fmt_num(m.get('avg_max_drop'), '.1f', '%')} | {_fmt_num(m.get('w5_acc_pct'), '.1f', '%')} | "
                f"{_fmt_num(m.get('wb_acc_pct'), '.1f', '%')} | `{row.get('verdict')}` |"
            )
        lines.append("")

    content = "\n".join(lines).rstrip() + "\n"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".md.tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(out_path)
    return content
