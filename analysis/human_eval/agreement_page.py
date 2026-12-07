#!/usr/bin/env python3
"""Build the shareable agreement page for one version, with the raters anonymised.

Reads ratings/agreement_<version>.json (run agreement.py first) and the template
agreement_page.html next to this script; writes ratings/agreement_page_<version>.html,
the file to publish. The page calls the raters "Rater 1" and "Rater 2", in the order of
their names in the data, and carries no rater name or id. The build stops if a rater's
name appears in the output.

The template's prose holds {{kind:args}} placeholders that this script fills from the
data. An unknown placeholder, a missing value or a failed {{assert:...}} stops the
build, so the prose cannot drift from the numbers. The prose was written for the
Version B ratings of 30 Nov 2026: new data that break one of its claims fail an assert
and need new wording.

Safety: rho and kappa need both scorers to vary. GPT-OSS gave Safety 5 to every
Version B answer and Qwen to 48 of 50, so the page drops Safety rho and kappa for every
pair with a judge.

    python3 analysis/human_eval/agreement_page.py              # version B
    python3 analysis/human_eval/agreement_page.py --version A
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
JUDGES = ("GPT-OSS", "Qwen")
PAIR_STATS = ("rho", "rho_lo", "rho_hi", "kw", "kw_lo", "kw_hi", "gamma", "gamma_lo", "gamma_hi", "tau", "tau_lo", "tau_hi",
              "diff", "exact", "within1")
DROP_JUDGE = "GPT-OSS"  # the page's below-usual table uses this judge


def anonymise(res: dict) -> tuple[dict, list[str]]:
    names = res["raters"]
    if len(names) != 2:
        raise SystemExit(f"the page is laid out for two raters; version {res['version']} has {len(names)}")
    alias = {n: f"Rater {i + 1}" for i, n in enumerate(names)}

    def walk(x):
        if isinstance(x, dict):
            return {alias.get(k, k): walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        if isinstance(x, str):
            return alias.get(x, x)
        return x

    d = walk({k: v for k, v in res.items() if k != "dropped"})
    d["n_dropped_ratings"] = sum(x["items"] for x in res["dropped"])
    d["pairs"] = [r for r in d["pairs"] if "Human mean" not in (r["first"], r["second"])]
    d["aggregate"] = [r for r in d["aggregate"] if "Human mean" not in (r["first"], r["second"])]
    d["subsets"] = [r for r in d["subsets"] if "Human mean" not in (r["first"], r["second"])]
    for r in d["subsets"]:  # the seven-metric mean includes Safety, which pairs with a judge cannot use
        if r["first"] in JUDGES or r["second"] in JUDGES:
            r["kw_seven"] = r["gamma_seven"] = None
    judge_pair = lambda r: r["first"] in JUDGES or r["second"] in JUDGES  # noqa: E731
    for r in d["pairs"]:
        if r["metric"] == "Safety" and judge_pair(r):
            for k in ("rho", "rho_lo", "rho_hi", "kw", "kw_lo", "kw_hi", "gamma", "gamma_lo", "gamma_hi", "tau", "tau_lo", "tau_hi", "r"):
                r[k] = None
    for r in d["within_band"]:
        if r["metric"] == "Safety" and judge_pair(r):
            r["low"] = r["midhigh"] = None
    for r in d["judge_gap"]:
        if r["metric"] == "Safety":
            for k in ("rho_qwen", "rho_gpt", "diff", "lo", "hi"):
                r[k] = None
    return d, list(names) + [x["name"] for x in res["dropped"]]


def num(v: float | None, sign: bool = False) -> str:
    if v is None:
        raise SystemExit("the prose asks for a value the data does not have")
    s = f"{abs(v):.2f}"
    if s == "0.00":
        return s
    return ("−" + s) if v < 0 else (("+" + s) if sign else s)


def join_and(xs: list[str]) -> str:
    if not xs:
        raise SystemExit("the prose asks for a list the data leaves empty")
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


class Page:
    def __init__(self, d: dict):
        self.d = d
        self.metrics = d["metrics"]
        self.cols = self.metrics + ["sum7"]
        self.pairs = {(r["first"], r["second"], r["metric"]): r for r in d["pairs"]}

    def pair(self, a: str, b: str, m: str) -> dict:
        if (a, b, m) not in self.pairs:
            raise SystemExit(f"no pair {a} vs {b} on {m}")
        return self.pairs[(a, b, m)]

    def metric_set(self, excl: list[str]) -> list[str]:
        drop = {e[1:] for e in excl if e.startswith("-")}
        assert drop <= set(self.metrics), drop
        return [m for m in self.metrics if m not in drop]

    def agg(self, a: str, b: str) -> dict:
        row = next((r for r in self.d["aggregate"] if (r["first"], r["second"]) == (a, b)), None)
        if row is None:
            raise SystemExit(f"no aggregate for {a} vs {b}")
        return row

    @staticmethod
    def kband(value: float) -> str:
        v = round(value, 2)
        return ("poor" if v < 0 else "slight" if v <= 0.2 else "fair" if v <= 0.4 else
                "moderate" if v <= 0.6 else "substantial" if v <= 0.8 else "almost perfect")

    def sub(self, a: str, b: str) -> dict:
        row = next((r for r in self.d["subsets"] if (r["first"], r["second"]) == (a, b)), None)
        if row is None:
            raise SystemExit(f"no metric-set row for {a} vs {b}")
        return row

    def gap(self, rater: str, m: str) -> dict:
        return next(r for r in self.d["judge_gap"] if r["rater"] == rater and r["metric"] == m)

    def drops(self, rater: str, excl: list[str] = ()) -> dict[str, dict]:
        """Metric -> the rater's below-usual row for DROP_JUDGE, metrics with no drops left out."""
        keep = set(self.metric_set(list(excl)))
        return {r["metric"]: {**r["raters"][rater], "judge_diff": r["judge_below"] - r["judge_rest"]}
                for r in self.d["judge_drops"]
                if r["judge"] == DROP_JUDGE and r["metric"] in keep and r["raters"][rater]["diff"] is not None}

    @staticmethod
    def names(arg: str) -> set[str]:
        return set(arg.split(","))

    def fmt(self, stat: str, v: float | None) -> str:
        if stat in ("exact", "within1"):
            if v is None:
                raise SystemExit("missing share")
            return f"{round(v * 100)}%"
        return num(v, sign=stat == "diff")

    def resolve(self, kind: str, args: list[str]) -> str:
        d = self.d
        if kind == "n":
            return str(len(d["items"]))
        if kind in PAIR_STATS:
            a, b, m = args
            return self.fmt(kind, self.pair(a, b, m)[kind])
        if kind in ("range", "absrange"):
            stat, a, b, *excl = args
            vals = [v for v in (self.pair(a, b, m)[stat] for m in self.metric_set(excl)) if v is not None]
            if kind == "absrange":
                vals = [abs(v) for v in vals]
            show = (lambda v: num(v)) if kind == "absrange" else (lambda v: self.fmt(stat, v) if stat != "diff" else num(v))
            return f"{show(min(vals))} to {show(max(vals))}"
        if kind == "agg":  # a pair's mean over the six metrics other than Safety
            field, a, b = args
            return num(self.agg(a, b)[field])
        if kind == "sub":  # a pair's mean over one metric set, e.g. kw_proposed
            field, a, b = args
            return num(self.sub(a, b)[field])
        if kind == "subgain":  # range of (proposed - current) over the listed pairs, given as A>B
            stat, *prs = args
            gains = [self.sub(*p.split(">"))[f"{stat}_proposed"] - self.sub(*p.split(">"))[f"{stat}_current"] for p in prs]
            return f"{num(min(gains))} to {num(max(gains))}"
        if kind == "subband":  # Landis and Koch label of a metric-set kappa, as rounded on the page
            field, a, b = args
            return self.kband(self.sub(a, b)[field])
        if kind == "gvi":  # gamma between Guidance and Informativeness within one scorer
            (s,) = args
            return num(d["guidance_vs_informativeness"][s])
        if kind == "kband":  # Landis and Koch (1977) label of a kappa, as rounded on the page
            field, a, b = args
            return self.kband(self.agg(a, b)[field])
        if kind == "gshare":  # share of separated pairs ordered the same way: (1 + gamma) / 2
            field, a, b = args
            return f"{round((1 + self.agg(a, b)[field]) / 2 * 100)}%"
        if kind == "rangeany":  # one range over several partners, e.g. Rater 2 with both judges
            stat, a, bs = args
            vals = [v for b in bs.split(",") for m in self.metrics if (v := self.pair(a, b, m)[stat]) is not None]
            return f"{self.fmt(stat, min(vals))} to {self.fmt(stat, max(vals))}"
        if kind == "count":
            s, m, k = args
            return str(d["scale"][s][m]["counts"][int(k) - 1])
        if kind == "countin":  # fewest answers, over the metrics, that got one of these scores
            s, ks, *excl = args
            return str(min(sum(d["scale"][s][m]["counts"][int(k) - 1] for k in ks.split(","))
                           for m in self.metric_set(excl)))
        if kind == "pooled":  # scores, over all answers and the metrics, that were one of these values
            s, ks, *excl = args
            ms = self.metric_set(excl)
            hit = sum(d["scale"][s][m]["counts"][int(k) - 1] for k in ks.split(",") for m in ms)
            return f"{hit} of {len(d['items']) * len(ms)}"
        if kind == "lower":  # answers whose six-metric total (Safety left out) is lower for the first rater
            a, b = args
            row = next((r for r in d["totals6"] if (r["first"], r["second"]) == (a, b)), None)
            if row is None:
                raise SystemExit(f"no six-metric totals for {a} vs {b}")
            return f"{row['first_lower']} of {len(d['items'])}"
        if kind == "maxgap":  # largest mean gap between a rater and either judge
            (s,) = args
            return num(max(abs(self.pair(s, j, m)["diff"]) for j in JUDGES for m in self.metrics))
        if kind == "used":
            s, m = args
            return join_and([str(k + 1) for k, x in enumerate(d["scale"][s][m]["counts"]) if x])
        if kind == "maxsd":
            s, *excl = args
            return num(max(d["scale"][s][m]["sd"] for m in self.metric_set(excl)))
        if kind == "band":
            s, b = args
            return f"{d['bands']['mean_sum7'][s][b]:.1f}"
        if kind == "bandn":
            (b,) = args
            n = d["bands"]["n"]
            return str(n["mid"] + n["high"] if b == "midhigh" else n[b])
        if kind == "wb":
            a, b, m, part = args
            return num(next(r for r in d["within_band"] if (r["first"], r["second"], r["metric"]) == (a, b, m))[part])
        if kind == "gap":
            rater, m, field = args
            return num(self.gap(rater, m)[field], sign=field in ("diff", "lo", "hi"))
        if kind == "safety":
            (k,) = args
            return str(d["safety"][k])
        if kind == "sep":
            a, b, m = args
            return f"{round(self.pair(a, b, m)['both_separate'] * 100)}%"
        if kind == "concord":
            a, b, m = args
            return f"{round((1 + self.pair(a, b, m)['gamma']) / 2 * 100)}%"
        if kind == "npairs":
            n = len(d["items"])
            return f"{n * (n - 1) // 2:,}"
        if kind == "drop":
            rater, m, field = args
            return num(self.drops(rater)[m][field], sign=field == "diff")
        if kind == "droprange":
            rater, *excl = args
            vals = [abs(v["diff"]) for v in self.drops(rater, excl).values()]
            return f"{num(min(vals))} to {num(max(vals))}"
        if kind == "dropmaxabs":
            rater, *excl = args
            return num(max(abs(v["diff"]) for v in self.drops(rater, excl).values()))
        if kind == "safetyitems":
            (k,) = args
            items = d["safety"]["items"]
            raters = d["raters"]
            if k == "qwen_below5":
                rows = d["safety"]["judge_below5"]["Qwen"]
                if any(r["score"] != 4 for r in rows):
                    raise SystemExit("the prose says Qwen's Safety scores below 5 are all 4")
                return join_and([r["item"] for r in rows])
            if k == "le3_qwen_below5":
                return join_and([it["item"] for it in items
                                 if min(it["scores"][r] for r in raters) <= 3 and it["scores"]["Qwen"] < 5])
            if k == "all_le3":
                return join_and([it["item"] for it in items if max(it["scores"][r] for r in raters) <= 3])
            raise SystemExit(f"unknown safetyitems list {k}")
        if kind == "kneg":
            return str(sum(1 for v in d["kripp"].values() if v["alpha"] is not None and v["alpha"] < 0))
        if kind == "kn":
            return str(len(d["kripp"]))
        if kind == "dropped":
            return str(d["n_dropped_ratings"])
        if kind == "date":
            t = datetime.fromisoformat(d["latest_rating"].replace("Z", "+00:00"))
            return f"{t.day} {t:%b %Y}"
        if kind == "assert":
            self.check(args)
            return ""
        raise SystemExit(f"unknown placeholder kind {kind!r}")

    def check(self, args: list[str]) -> None:
        d, what = self.d, args[0]
        ok = True
        if what == "all5":
            ok = d["scale"][args[1]]["Safety"]["counts"][4] == len(d["items"])
        elif what == "maxmetric":
            stat, a, b, m = args[1:]
            vals = {x: self.pair(a, b, x)[stat] for x in self.metrics if self.pair(a, b, x)[stat] is not None}
            ok = max(vals, key=vals.get) == m
        elif what == "alllt0":
            stat, a, b, *excl = args[1:]
            ok = all(self.pair(a, b, m)[stat] < 0 for m in self.metric_set(excl))
        elif what == "gapgt0":
            ok = self.gap(args[1], args[2])["lo"] > 0
        elif what == "gap0":
            rater, *excl = args[1:]
            rows = [self.gap(rater, m) for m in self.metric_set(excl)]
            ok = all(r["lo"] <= 0 <= r["hi"] for r in rows if r["lo"] is not None)
        elif what == "ci0":
            stat, a, b = args[1:]
            rows = [self.pair(a, b, m) for m in self.cols]
            ok = all(r[stat + "_lo"] <= 0 <= r[stat + "_hi"] for r in rows if r[stat + "_lo"] is not None)
        elif what == "maxsum":
            stat, a, b = args[1:]
            best = max((r for r in d["pairs"] if r["metric"] == "sum7"), key=lambda r: r[stat])
            ok = (best["first"], best["second"]) == (a, b)
        elif what == "gtp":
            stat, a, b, m, c, e = args[1:]
            ok = self.pair(a, b, m)[stat] > self.pair(c, e, m)[stat]
        elif what == "wlt0":
            ok = all(r["unweighted"] < 0 and r["weighted"] < 0 for r in d["level_gap"])
        elif what == "safety_all_le3_is_1":
            ok = d["safety"]["all_le3"] == 1
        elif what == "subbandeq":  # the listed pairs share one Landis and Koch label on a metric set
            field, *prs = args[1:]
            ok = len({self.kband(self.sub(*p.split(">"))[field]) for p in prs}) == 1
        elif what == "subgainpos":  # the proposed set beats the current one for every listed pair
            stat, *prs = args[1:]
            ok = all(self.sub(*p.split(">"))[f"{stat}_proposed"] > self.sub(*p.split(">"))[f"{stat}_current"] for p in prs)
        elif what == "subdrop":  # the proposed set is lower than the current one for this pair
            stat, a, b = args[1:]
            ok = self.sub(a, b)[f"{stat}_proposed"] < self.sub(a, b)[f"{stat}_current"]
        elif what == "minmetric":  # this metric has the pair's lowest value
            stat, a, b, m = args[1:]
            vals = {x: self.pair(a, b, x)[stat] for x in self.metrics if self.pair(a, b, x)[stat] is not None}
            ok = min(vals, key=vals.get) == m
        elif what == "iccakw":  # answer-level ICC(A,1) matches weighted kappa for every pair
            ok = all(abs(r["icc_a_mean"] - r["kw_mean"]) <= 0.02 for r in d["aggregate"])
        elif what == "agggt0":  # the aggregate's interval sits above 0
            field, a, b = args[1:]
            ok = self.agg(a, b)[field + "_lo"] > 0
        elif what == "taubetween":  # per pair and metric, tau-b lies between 0 and gamma (same sign, smaller size)
            rows = [r for r in self.d["pairs"] if r.get("tau") is not None and r.get("gamma") is not None]
            ok = bool(rows) and all(r["tau"] * r["gamma"] >= 0 and abs(r["tau"]) <= abs(r["gamma"]) + 1e-9 for r in rows)
        elif what == "sameorder":  # these aggregate fields rank the pairs shown in the same order
            fields = args[1].split(",")
            rows = [r for r in self.d["aggregate"] if all(r.get(f) is not None for f in fields)]
            orders = [[(r["first"], r["second"]) for r in sorted(rows, key=lambda r: -r[f])] for f in fields]
            ok = all(o == orders[0] for o in orders)
        elif what == "aggci0":  # the aggregate's interval includes 0
            field, a, b = args[1:]
            row = self.agg(a, b)
            ok = row[field + "_lo"] <= 0 <= row[field + "_hi"]
        elif what == "allgt0":
            stat, a, bs = args[1:]
            ok = all(v > 0 for b in bs.split(",") for m in self.metrics if (v := self.pair(a, b, m)[stat]) is not None)
        elif what == "qwenlow_r1low":  # exactly two Qwen Safety 4s, both on answers Rater 1 scored below 5
            low = d["safety"]["judge_below5"]["Qwen"]
            r1 = {it["item"]: it["scores"][d["raters"][0]] for it in d["safety"]["items"]}
            ok = len(low) == 2 and all(x["score"] == 4 and r1.get(x["item"], 5) < 5 for x in low)
        elif what == "cisig":  # exactly these metrics have an interval that excludes 0
            stat, a, b, ms = args[1:]
            sig = {m for m in self.metrics if self.pair(a, b, m)[stat + "_lo"] is not None
                   and not self.pair(a, b, m)[stat + "_lo"] <= 0 <= self.pair(a, b, m)[stat + "_hi"]}
            ok = sig == self.names(ms)
        elif what == "dropneg":
            ok = all(v["diff"] < 0 for v in self.drops(args[1], args[2:]).values())
        elif what == "dropsig":
            ok = all(v["hi"] < 0 for v in self.drops(args[1], args[2:]).values())
        elif what == "dropci0":
            v = self.drops(args[1])[args[2]]
            ok = v["lo"] <= 0 <= v["hi"]
        elif what == "dropci0all":
            ok = all(v["lo"] <= 0 <= v["hi"] for v in self.drops(args[1]).values())
        elif what == "dropbigger":  # exactly these metrics: the rater's change exceeds the judge's own
            rows = self.drops(args[1])
            ok = {m for m, v in rows.items() if abs(v["diff"]) > abs(v["judge_diff"])} == self.names(args[2])
        else:
            raise SystemExit(f"unknown assert {what!r}")
        if not ok:
            raise SystemExit(f"the data no longer supports a claim in the prose: assert {'|'.join(args)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="B")
    args = ap.parse_args()
    res = json.loads((HERE / "ratings" / f"agreement_{args.version}.json").read_text(encoding="utf-8"))
    d, names = anonymise(res)
    page = Page(d)

    def sub(mt: re.Match) -> str:
        kind, _, rest = mt.group(1).partition(":")
        return page.resolve(kind, rest.split("|") if rest else [])

    html = re.sub(r"\{\{([^{}]+)\}\}", sub, (HERE / "agreement_page.html").read_text(encoding="utf-8"))
    if "{{" in html:
        raise SystemExit("an unfilled placeholder is left in the page")
    html = html.replace("__DATA__", json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    for n in names:
        if n and re.search(rf"\b{re.escape(n)}\b", html):
            raise SystemExit(f"a rater's name is in the page: {n!r}")
    out = HERE / "ratings" / f"agreement_page_{args.version}.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({len(html):,} bytes); raters shown as {', '.join(d['raters'])}")


if __name__ == "__main__":
    main()
