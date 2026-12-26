"""Answer historical UCI 296 questions with bounded, aggregate calculations."""
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import re

PROMPTS: dict[str, list[str]] = {
    "overview": [
        "What are the main findings on hospital readmissions?",
        "Summarize the study and its key results.",
        "How many patients returned within 30 days?",
        "What was the overall early return rate?",
        "What's the overall readmission rate?",
        "What percentage of patients were readmitted within 30 days?",
        "Give me an executive overview of the diabetes cohort.",
    ],
    "coverage": [
        "What changes if we review 1+ instead of 3+ prior stays?",
        "How many returns would a minimum of two prior visits cover?",
        "What share of readmissions falls outside a 3+ review?",
        "Compare coverage and workload for all review thresholds.",
        "Compare review thresholds of 1+ and 3+ prior visits.",
        "What if we only review people with two previous stays?",
        "How many patients had at least one prior admission?",
        "Explain the 9.1 times increase in review volume.",
    ],
    "prior_visits": [
        "Which prior stay group had the highest rate and which had the most returns?",
        "Which group returned most often?",
        "How often did patients with no prior hospital visits return?",
        "What was the readmission rate for exactly two prior stays?",
        "Compare readmission counts by previous inpatient visits.",
        "Why is the highest return rate different from the highest case volume?",
        "How do rates compare with 3+ versus zero prior stays?",
    ],
    "diagnosis": [
        "Which primary diagnoses had the most readmissions?",
        "Which diagnosis groups had above-average return rates?",
        "Compare injury and poisoning with circulatory diagnoses.",
        "How many patients had a primary diagnosis of diabetes?",
        "What was the readmission rate for respiratory diagnoses?",
    ],
    "age": [
        "Does the prior stay pattern persist after age adjustment?",
        "How do return rates vary across age bands?",
        "Which age group had the highest readmission rate?",
        "What was the rate among people aged 70 and older?",
        "Compare crude and age-standardized rates for prior visits.",
    ],
    "discharge": [
        "How do returns compare after discharge home and transfer to rehab?",
        "Which discharge destinations had the highest rates?",
        "Compare emergency and elective admissions.",
        "What was the return rate by admission type?",
        "How many patients returned after going to a skilled nursing facility?",
    ],
    "treatment": [
        "How did return rates differ with medication changes?",
        "Compare HbA1c testing and no recorded result.",
        "Show the return rates by A1c result category.",
        "What proportion of patients changed diabetes medications?",
        "Compare the observed early returns with and without a lab result.",
    ],
    "cohort": [
        "How did 101,766 encounters become 69,973 patients?",
        "Which exclusions and eligibility rules defined the cohort?",
        "How were repeat encounters handled?",
        "Where did the data come from and what are its limitations?",
        "What do the UCI readmission outcome labels mean?",
    ],
}

_SNAPSHOT = json.loads(Path(__file__).with_name("data").joinpath("hospital.json").read_text(encoding="utf-8"))
SOURCE = _SNAPSHOT["source"]
TABLES = _SNAPSHOT["tables"]
TOTAL = TABLES["overview"][0]
N, RETURNS = TOTAL["patients"], TOTAL["early_returns"]


def _percent(part, total):
    return (Decimal(part) * 100 / total).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)


def _rate(r):
    return _percent(r["early_returns"], r["patients"])


def _fraction(r):
    return f"{r['early_returns']:,} of {r['patients']:,} ({_rate(r)}%)"


def _finding(title, answer, note, rows, table):
    return {"title": title, "answer": answer, "note": f"{note} UCI 296 · {table}.csv", "rows": rows}


def _report(summary, findings, *related):
    return {"summary": summary, "findings": findings,
            "followups": [PROMPTS[key][0] for key in related]}


def _lead(finding, workings, *related):
    """Keep the answer visible with its supporting evidence collapsed."""
    return _report(finding["answer"], [{**finding, "answer": workings}], *related)


def _rates(table, label, name):
    return [{label: name(r), "Patients": f"{r['patients']:,}", "Early returns": f"{r['early_returns']:,}",
             "Return rate": f"{_rate(r)}%"} for r in TABLES[table]]


_NUMBERS = {"zero": 0, "none": 0, "no": 0, "one": 1, "two": 2, "three": 3, "four": 4,
            "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_STAY_NUMBER = re.compile(r"(?<![\w.,])(" + "|".join(_NUMBERS) + r"|\d+)(?!\w|[.,]\d|%)")


def _stay_levels(q):
    # Exclude the outcome window and CV statistics before parsing counts of prior stays.
    text = re.sub(r"\b(?:(?:under|fewer than|less than|within) )?30[- ]?days?\b|"
                  r"\b\d[\d,]*(?:\.\d+)?\s*(?:%|×|times|x\b)", "", q)
    if re.search(r"(?<!\w)-\d|\d\.\d", text):
        raise ValueError("Prior stays are whole numbers. Try 0, 1, 2 or 3+.")
    if re.search(r"\b(?:under|fewer than|less than|at most|up to|no more than)\b|<", text):
        raise ValueError("Review rules use minimum prior stays. Ask about 1+, 2+ or 3+.")
    text = re.sub(r"\bno\b(?!\s+(?:prior|previous|earlier|stays?|visits?|admissions?))", "", text)
    levels = []
    for match in _STAY_NUMBER.finditer(text):
        value = match[0]
        level = int(value) if value.isdigit() else _NUMBERS[value]
        if re.search(r"(?:more than|over|>)\s*$", text[:match.start()]):
            level += 1
        if level > 3 or (level == 3 and "exactly" in text):
            raise ValueError("The highest published group combines three or more prior stays. "
                             "Individual counts within that group are unavailable.")
        if level not in levels:
            levels.append(level)
    if not levels and re.search(r"\bany prior|\bat least a\b", text):
        return [1]
    return levels


def _prior_finding(levels=()):
    groups = TABLES["prior_visits"]
    low, high = groups[0], groups[-1]
    multiple = high["early_returns"] * low["patients"] / (low["early_returns"] * high["patients"])
    if levels:
        answer = " ".join(
            f"With {groups[i]['prior_visits']} prior {'stay' if i == 1 else 'stays'}, "
            f"{_fraction(groups[i])} returned early. That accounts for "
            f"{_percent(groups[i]['early_returns'], RETURNS)}% of all early returns." for i in levels)
    else:
        answer = (f"The 3+ group had the highest rate at {_rate(high)}%, {multiple:.2f} times the "
                  f"zero-stay rate. The zero-stay group accounted for {low['early_returns']:,} of "
                  f"{RETURNS:,} early returns ({_percent(low['early_returns'], RETURNS)}%).")
    rows = _rates("prior_visits", "Prior stays", lambda r: r["prior_visits"])
    for row, group in zip(rows, groups):
        row["Share of returns"] = f"{_percent(group['early_returns'], RETURNS)}%"
    return _finding("Return rate and case volume", answer,
                    f"Each patient appears once. Rates use patients in each group. Shares use all {RETURNS:,} early returns.",
                    rows, "prior_visits")


def _coverage_finding(levels=()):
    rules = TABLES["review_coverage"]
    if len(levels) == 1:
        r = rules[levels[0]]
        label = "An unrestricted review" if not levels[0] else f"A minimum of {levels[0]} prior {'stay' if levels[0] == 1 else 'stays'}"
        answer = (f"{label} includes {r['patients']:,} patients ({_percent(r['patients'], N)}% of the cohort) "
                  f"and covers {r['early_returns']:,} of "
                  f"{RETURNS:,} early returns ({_percent(r['early_returns'], RETURNS)}%). "
                  f"{r['returns_outside_group']:,} returns ({_percent(r['returns_outside_group'], RETURNS)}%) fall outside that group. "
                  f"The return rate among included patients is {_rate(r)}%.")
    else:
        lo, hi = (min(levels), max(levels)) if levels else (1, 3)
        broad, narrow = rules[lo], rules[hi]
        label = f"{lo}+" if lo else "all patients"
        answer = (f"Going from {hi}+ to {label} expands the review from {narrow['patients']:,} to "
                  f"{broad['patients']:,} patients ({broad['patients'] / narrow['patients']:.1f}×). "
                  f"Coverage rises from {_percent(narrow['early_returns'], RETURNS)}% to "
                  f"{_percent(broad['early_returns'], RETURNS)}%, including "
                  f"{broad['early_returns'] - narrow['early_returns']:,} additional recorded returns.")
    rows = [{"Minimum stays": f"{r['minimum_prior']}+" if r["minimum_prior"] else "All",
             "Patients": f"{r['patients']:,}", "Covered": f"{r['early_returns']:,}",
             "Coverage": f"{_percent(r['early_returns'], RETURNS)}%", "Outside": f"{r['returns_outside_group']:,}"}
            for r in rules]
    return _finding("Review workload and coverage", answer,
                    f"Divide covered returns by {RETURNS:,}. These nested scenarios overlap. "
                    "Coverage cannot establish how many returns a review could prevent.", rows, "review_coverage")


def _cohort(q):
    flow = TABLES["cohort_flow"][0]
    removed = flow["deaths"] + flow["hospice"] + flow["invalid_discharge"]
    steps = [("Source encounters", flow["raw_encounters"]),
             ("Repeat encounters removed", flow["repeat_encounters"]),
             ("Unique patients", flow["index_visits"]), ("Deaths excluded", flow["deaths"]),
             ("Hospice discharges excluded", flow["hospice"]),
             ("Invalid discharges excluded", flow["invalid_discharge"]), ("Final cohort", N)]
    selection = _finding("From encounters to patients",
                         f"Removing {flow['repeat_encounters']:,} repeat encounters left {flow['index_visits']:,} "
                         f"patients. Excluding {removed:,} ineligible first stays left {N:,} patients.",
                         "Visit dates are unavailable. We used the lowest encounter ID per patient before exclusions.",
                         [{"Step": step, "Count": f"{count:,}"} for step, count in steps], "cohort_flow")
    labels = {"NO": "No return recorded", "<30": "Under 30 days", ">30": "Later return"}
    outcome = _finding("How an early return was counted",
                       f"Only the under-30-day label counted as an early return. All {N:,} patients stayed in the denominator.",
                       "Other hospitals may have recorded returns outside this dataset.",
                       [{"Outcome": labels[r["outcome"]], "Patients": f"{r['patients']:,}",
                         "Share": f"{_percent(r['patients'], N)}%"} for r in TABLES["outcomes"]], "outcomes")
    if re.search(r"outcome|labels?|later return", q):
        counts = {r["outcome"]: r["patients"] for r in TABLES["outcomes"]}
        summary = (f"Of {N:,} patients, {RETURNS:,} ({_rate(TOTAL)}%) had a return in fewer than 30 days, "
                   f"{counts['>30']:,} had a later return and {counts['NO']:,} had no recorded return.")
    elif re.search(r"source|come from|limitations|dataset|where", q):
        summary = (f"UCI 296 covers 130 US hospitals in 1999–2008. It lacks visit dates and may miss "
                   f"returns outside the observed system. {SOURCE['doi']}")
    else:
        summary = (f"Of {flow['raw_encounters']:,} encounters, {flow['index_visits']:,} were the first on file "
                   f"for each patient. Excluding {flow['deaths']:,} deaths, {flow['hospice']:,} hospice "
                   f"discharges and {flow['invalid_discharge']} invalid discharges left {N:,} patients.")
    return _report(summary, [selection, outcome], "overview", "coverage", "age")


def _comparison(table, heading, label, name, note, selected=()):
    records = TABLES[table]
    highest = max(records, key=lambda r: r["early_returns"] / r["patients"])
    most = max(records, key=lambda r: r["early_returns"])
    if selected:
        answer = " ".join(f"In the {name(r).lower()} group, {_fraction(r)} returned early." for r in selected)
    else:
        answer = (f"{name(highest)} had the highest listed rate at {_rate(highest)}% "
                  f"({highest['early_returns']:,} of {highest['patients']:,}). "
                  f"{name(most)} accounted for the most early returns at {most['early_returns']:,}.")
    return _finding(heading, answer, note, _rates(table, label, name), table)


def _diagnosis(q):
    groups = TABLES["diagnosis"]
    known = N - TOTAL["missing_primary"]
    events = sum(r["early_returns"] for r in groups)
    above = [r["diagnosis_group"] for r in groups if r["early_returns"] * known > events * r["patients"]]
    selected = [r for r in groups if r["diagnosis_group"].lower() in q or
                (r["diagnosis_group"] == "Injury and poisoning" and re.search(r"injur|poison", q))]
    result = _comparison("diagnosis", "Primary diagnosis", "Diagnosis", lambda r: r["diagnosis_group"],
                         f"Excluded {TOTAL['missing_primary']} patients without a primary diagnosis. "
                         "Each rate uses the patients in that diagnosis group.", selected)
    summary = (f"{', '.join(above[:-1])} and {above[-1]} exceeded the known-diagnosis average of "
               f"{_percent(events, known)}% ({events:,} of {known:,}).")
    if re.search(r"above.average|exceed|above the average", q):
        return _report(summary, [result], "discharge", "age", "cohort")
    return _lead(result, summary, "discharge", "age", "cohort")


_DESTINATIONS = {1: "Home", 2: "Short-term hospital", 3: "Skilled nursing facility",
                 4: "Intermediate care facility", 5: "Other inpatient institution",
                 6: "Home with health services", 7: "Left against medical advice",
                 18: "Unspecified", 22: "Rehabilitation facility", 25: "Not mapped"}


def _discharge(q):
    if re.search(r"admission type|type of admission|emergency|elective|urgent|newborn|trauma", q):
        selected = [r for r in TABLES["admission_type"] if r["admission_type"].lower() in q]
        result = _comparison("admission_type", "Admission type", "Admission", lambda r: r["admission_type"],
                             "Small groups have unstable rates. Compare the counts alongside the percentages.", selected)
        newborn = next(r for r in TABLES["admission_type"] if r["admission_type"] == "Newborn")
        summary = f"These admission types cover all {N:,} patients. Only {newborn['patients']} patients were in the newborn group."
    else:
        codes = {int(v) for v in re.findall(r"\bcode\s*(\d+)", q)}
        if codes.difference(_DESTINATIONS):
            raise ValueError("Only the ten highest-rate discharge codes with more than 100 patients are available.")
        for pattern, code in [(r"rehab", 22), (r"nursing|\bsnf\b", 3), (r"short.term", 2),
                              (r"intermediate", 4), (r"against medical advice|\bama\b", 7),
                              (r"home (?:health|with)", 6), (r"\bhome\b(?! (?:health|with))", 1)]:
            if re.search(pattern, q):
                codes.add(code)
        selected = [r for r in TABLES["discharge"] if r["code"] in codes]
        result = _comparison("discharge", "Discharge destination", "Destination", lambda r: _DESTINATIONS[r["code"]],
                             "Care needs and transfer coding may differ. These rates cannot establish effects of discharge decisions.",
                             selected)
        summary = "The discharge comparison covers the ten highest rates among destinations with more than 100 patients each."
    return _lead(result, summary, "diagnosis", "prior_visits", "treatment")


def _treatment(q):
    findings = []
    if re.search(r"a1c|test|lab result|glycat", q):
        missing, tested = TABLES["a1c_testing"]
        findings.append(_finding(
            "HbA1c testing",
            f"The recorded return rate was {_rate(tested)}% with a result and {_rate(missing)}% without one.",
            "A missing result means no test was recorded. Testing was not randomly assigned.",
            _rates("a1c_testing", "HbA1c", lambda r: r["testing"]), "a1c_testing"))
        if re.search(r"categor|level|normal|result|[78]", q):
            names = {"None": "No result", "Norm": "Normal", ">7": ">7", ">8": ">8"}
            findings.append(_comparison("a1c", "Recorded result categories", "Result",
                                        lambda r: names[r["a1c_result"]],
                                        "UCI assigns one label per stay. The >7 and >8 labels describe separate groups."))
    if "med" in q or not findings:
        unchanged, changed = TABLES["medication_change"]
        findings.append(_finding(
            "Medication changes",
            f"{changed['patients']:,} patients ({_percent(changed['patients'], N)}%) had a recorded change. "
            f"The early return rate was {_rate(changed)}% with a change and {_rate(unchanged)}% without one.",
            "The flag covers diabetes medications. Illness severity may differ across groups.",
            _rates("medication_change", "Medication", lambda r: r["change_status"]), "medication_change"))
    primary = 1 if len(findings) > 1 and re.search(r"categor|level|normal", q) else 0
    headline = findings[primary]["answer"]
    findings[primary]["answer"] = "These historical comparisons are unadjusted. They cannot establish treatment effects."
    return _report(headline, findings, "age", "diagnosis", "cohort")


def _age_range(q):
    # Only aggregate entire published decades. Never interpolate part of an age band.
    text = re.sub(r"\b30[- ]?days?\b", "", q)
    if m := re.search(r"\b(\d{1,2})\s*(?:[-–]|to|through|and)\s*(\d{1,2})\b", text):
        lo, hi = map(int, m.groups())
    elif m := re.search(r"\b(?:under|below|younger than)\s*(\d{1,3})", text):
        lo, hi = 0, int(m[1]) - 1
    elif m := re.search(r"\b(\d{1,2})\s*(?:\+|(?:or|and) (?:older|over|above))", text):
        lo, hi = int(m[1]), 99
    elif m := re.search(r"\b(\d0)s\b", text):
        lo, hi = int(m[1]), int(m[1]) + 9
    elif re.search(r"\d", text):
        raise ValueError("Ages are grouped by decade. Try ages 60–69, 70+ or under 40.")
    else:
        return None
    if lo > hi or lo % 10 or hi % 10 != 9 or hi > 99:
        raise ValueError("Age ranges must cover complete decades, such as 60–79 or 70+.")
    return lo, hi


def _age(q):
    if re.search(r"adjust|standardi[sz]|age mix|age distribution|crude", q):
        adjusted = TABLES["age_standardized"]
        raw = {r["prior_visits"]: r for r in TABLES["prior_visits"]}
        rows = [{"Prior stays": r["prior_visits"], "Patients": f"{raw[r['prior_visits']]['patients']:,}",
                 "Observed": f"{_rate(raw[r['prior_visits']])}%", "Age-adjusted": f"{r['standardized_pct']}%"}
                for r in adjusted]
        answer = (f"With the same age mix, return rates rose from {rows[0]['Age-adjusted']} for zero prior "
                  f"stays to {rows[-1]['Age-adjusted']} for 3+. The smallest age-by-visit group contained "
                  f"{min(r['smallest_cell'] for r in adjusted)} patients.")
        finding = _finding("Observed and standardized rates", answer,
                           "SQL weights rates for ages 0–39, 40–59, 60–79 and 80–99 by their shares of the full cohort.",
                           rows, "age_standardized")
        return _lead(finding, "The pattern persisted after age standardization. Other differences, including illness severity, remain unadjusted.",
                     "prior_visits", "coverage", "cohort")
    bounds = _age_range(q)
    if bounds:
        lo, hi = bounds
        selected = [r for r in TABLES["age"] if lo <= r["age_midpoint"] <= hi]
        group = {k: sum(r[k] for r in selected) for k in ("patients", "early_returns")}
        summary = f"Among patients aged {lo}–{hi}, {_fraction(group)} returned within 30 days."
    else:
        summary = f"The ten age bands cover {N:,} patients, each counted once."
    finding = _comparison("age", "Age at the selected stay", "Age",
                          lambda r: f"{r['age_midpoint'] - 5}–{r['age_midpoint'] + 4}",
                          "For a combined age range, divide total early returns by total patients across the selected bands.")
    if bounds:
        return _report(summary, [finding], "prior_visits", "diagnosis", "cohort")
    return _lead(finding, summary, "prior_visits", "diagnosis", "cohort")


def analyse(goal: str, question: str) -> dict:
    """Resolve the supported numeric scope after semantic goal selection."""
    if goal not in PROMPTS or not isinstance(question, str) or not question.strip():
        raise ValueError("Ask about cohort selection, readmission rates or review coverage.")
    q = " ".join(question.casefold().split())
    if re.search(r"predict|prescri|recommend|dosage|diagnose me|\bmy\b|should (?:i|we|a patient)|"
                 r"\bprevent(?:ed|able|ion)?\b|caus(?:e|al)|medical advice|treat me|patient (?:id|name|number)|"
                 r"best treatment|who should|which patients should|individual risk|should.*(?:treat|take|change)", q):
        raise ValueError("Only historical group comparisons are available. Individual advice, causal effects and predictions are outside this dataset.")
    if re.search(r"\b(?!30\b)\d+[- ]?days?\b|\b(?:19|20)\d\d\b|monthly|quarterly|yearly|"
                 r"trend over time|by (?:hospital|facility|state|year|month)|gender|race|ethnic|"
                 r"\b(?:weeks?|months?|yearly|daily|median stay|length of stay|icu|insulin)\b|"
                 r"\b(?:men|women|male|female|costs?|revenue|charges?|deaths? rate|mortality rate)\b", q):
        raise ValueError("The available data cover the full 1999–2008 cohort and the under-30-day outcome. That breakdown is unavailable.")
    dimensions = (r"\bage[ds]?\b|\byears? old\b|\b\d\d\s*[-–]\s*\d\d\b|\b[1-9]\d\+",
                  r"(?:prior|previous) (?:inpatient |hospital )?(?:stays?|admissions?|visits?)",
                  r"diagnos(?:is|es)|circulatory|respiratory", r"discharge (?:to|home|destination)|rehab",
                  r"a1c|medication change")
    scopes = {i for i, pattern in enumerate(dimensions) if re.search(pattern, q)}
    standardized = re.search(r"standardi[sz]|age.adjust|age mix|age distribution", q)
    if ((len(scopes) > 1 and not (standardized and scopes <= {0, 1}))
            or (standardized and not scopes <= {0, 1})):
        raise ValueError("The published tables describe separate groups. Ask about one grouping or the age-standardized prior stay rates.")
    if re.search(r"\b(?:price\w*|expensive|cheap\w*|medication costs?)\b", q):
        raise ValueError("The hospital study reports early returns. Medication prices are unavailable.")
    if 0 in scopes or standardized:
        return _age(q)
    if not scopes and not re.search(r"prior|previous|threshold|review|coverage|workload", q):
        if re.search(r"\b(?:unique patients|distinct patients|patients (?:were|are) (?:eligible|included)|cohort size)\b",q):
            return _cohort(q)
        if re.search(r"\b(?:overall|all patients|average)\b",q) and re.search(r"readmission|rate|return",q):
            goal = "overview"
    if goal in ("prior_visits", "coverage", "overview") and re.search(
            r"prior|previous|threshold|review|coverage|workload|[0123]\+", q):
        if re.search(r"exactly|zero prior|no prior", q):
            goal = "prior_visits"
        elif re.search(r"at least|minimum|\d\+|or more|threshold|review|cover|workload|more than|>=|≥", q):
            goal = "coverage"
        else:
            goal = "prior_visits" if goal == "overview" else goal
    if goal == "overview":
        low, high = TABLES["prior_visits"][0], TABLES["prior_visits"][-1]
        return _report(f"Of {N:,} patients, {RETURNS:,} ({_rate(TOTAL)}%) returned in fewer than 30 days. "
                       f"The highest rate was {_rate(high)}% with 3+ prior stays. Patients with no prior stays "
                       f"accounted for {low['early_returns']:,} early returns ({_percent(low['early_returns'], RETURNS)}%).",
                       [_prior_finding(), _coverage_finding()], "coverage", "age", "cohort")
    if goal == "coverage":
        levels = _stay_levels(q)
        result = _coverage_finding(levels)
        if (len(levels) == 1 and levels[0] in (1, 2) and "review" in q
                and not re.search(r"at least|minimum|\+|or more|threshold|more than|>=|≥", q)):
            exact = TABLES["prior_visits"][levels[0]]
            result["answer"] += (f" Exactly {levels[0]} prior {'stay' if levels[0] == 1 else 'stays'} would include {exact['patients']:,} patients and "
                                 f"{exact['early_returns']:,} returns.")
        return _lead(result, "Each rule includes everyone who meets the minimum number of prior inpatient stays.",
                     "prior_visits", "age", "cohort")
    if goal == "prior_visits":
        return _lead(_prior_finding(_stay_levels(q)), "The groups count inpatient stays in the previous year. Three or more stays form a single group.",
                     "coverage", "age", "diagnosis")
    if goal == "cohort":
        return _cohort(q)
    return {"diagnosis": _diagnosis, "age": _age, "discharge": _discharge, "treatment": _treatment}[goal](q)
