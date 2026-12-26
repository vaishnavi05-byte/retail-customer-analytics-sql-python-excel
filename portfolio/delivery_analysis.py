"""Deterministic, read-only analyses over the public Olist aggregates."""
import calendar
import json
from pathlib import Path
import re
from typing import NamedTuple
import unicodedata

PROMPTS = {
    "overview": [
        "How reliable were deliveries overall?",
        "Give me an executive overview of Olist delivery performance",
        "How many orders were eligible, late or missing dates?",
        "What was the on-time delivery rate?",
        "What is the overall late rate?",
        "What was the overall late delivery rate?",
        "What is the late delivery rate?",
        "What was the late delivery rate across all orders?",
        "What is the national late delivery rate?",
        "What percentage of orders were late?",
        "What was the late delivery rate across Brazil?",
        "How many late deliveries were there?",
        "How many orders are missing actual delivery dates?",
        "What is our overall delivery performance?",
        "Summarize the main findings",
        "What percentage arrived on time?",
        "How many deliveries arrived after the promised date?",
        "How many orders were delivered?",
    ],
    "priority": [
        "Which states should we investigate first?",
        "Rank states by late orders above a 5% benchmark",
        "Which states have the worst late rates with at least 500 eligible orders?",
        "Where are the most late deliveries?",
        "Which state has the most delays?",
        "Which destination had the fewest late deliveries?",
        "Which states have the highest on-time delivery rates?",
        "Which states have the highest late rate?",
        "Which state had the highest late delivery rate?",
        "Which state had the most late deliveries?",
        "Rank states by delivery risk",
        "Where are deliveries falling behind?",
        "How many late deliveries exceeded the national benchmark in RJ?",
        "What is the gap versus a 5% target in São Paulo?",
    ],
    "comparison": [
        "Compare Rio de Janeiro and São Paulo on late deliveries",
        "Why is RJ overrepresented among late orders?",
        "What share of late orders and eligible orders came from Rio?",
        "Compare SP against the national late rate",
        "Compare RJ and SP",
        "Compare SP and RJ",
        "Compare Rio and São Paulo",
        "RJ vs SP",
        "How late were orders in Rio de Janeiro?",
        "How late were deliveries in SP?",
        "How did Rio perform?",
        "What is the late rate for RJ?",
        "What is the late delivery rate in RJ?",
        "How did deliveries in Rio de Janeiro compare to the national average?",
        "What was São Paulo's late delivery rate?",
        "What proportion of all late deliveries came from Rio de Janeiro?",
        "How does Bahia compare to Brazil?",
    ],
    "trend": [
        "Which months had the highest late delivery rates?",
        "Show the monthly trend in delivery performance",
        "When were delays worst in RJ in 2018?",
        "How did late orders vary over time?",
        "What was the worst month for late deliveries?",
        "Show month by month late rates in 2018",
    ],
    "change": [
        "Why did late orders rise from February to March 2018?",
        "Separate the effect of volume and late rate changes",
        "Compare late deliveries in 2018-02 and 2018-03 for RJ",
        "How many extra delays came from increased order volume?",
        "What happened in March 2018?",
        "Why did deliveries get worse in March 2018?",
        "What changed in March 2018 compared with February?",
        "Why was there a spike in late deliveries in March 2018?",
        "What changed between 2017 and 2018?",
        "Compare the late delivery rate in 2017 vs 2018",
    ],
    "duration": [
        "How long did deliveries take in Rio de Janeiro?",
        "Show the median, average and p90 delivery times",
        "Which states had the slowest delivery times?",
        "Compare delivery days in RJ and SP",
        "How long does it take to deliver a package?",
        "What was the average delivery time?",
    ],
    "sales": [
        "What were merchandise sales and average order value?",
        "How many items and delivered orders were there?",
        "Which destinations contributed the most sales?",
        "Compare basket size and order value in SP and RJ",
        "What is total revenue?",
        "What was the average basket value?",
        "Which state had the highest average order value?",
        "Which state sold the most merchandise?",
        "How much merchandise was sold?",
    ],
    "stages": [
        "Which delivery stage took longest in March 2018?",
        "Compare handoff and carrier transit times for late and on-time orders",
        "Where were the delays between approval and delivery in RJ?",
        "How late did orders arrive relative to promise in 2018-03?",
    ],
}

_STATES = {
    "AC":"Acre", "AL":"Alagoas", "AM":"Amazonas", "AP":"Amapá", "BA":"Bahia", "CE":"Ceará",
    "DF":"Distrito Federal", "ES":"Espírito Santo", "GO":"Goiás", "MA":"Maranhão",
    "MG":"Minas Gerais", "MS":"Mato Grosso do Sul", "MT":"Mato Grosso", "PA":"Pará",
    "PB":"Paraíba", "PE":"Pernambuco", "PI":"Piauí", "PR":"Paraná", "RJ":"Rio de Janeiro",
    "RN":"Rio Grande do Norte", "RO":"Rondônia", "RR":"Roraima", "RS":"Rio Grande do Sul",
    "SC":"Santa Catarina", "SE":"Sergipe", "SP":"São Paulo", "TO":"Tocantins",
}
_PACKAGE = json.loads((Path(__file__).parent / "data" / "delivery.json").read_text(encoding="utf-8"))
PROVENANCE = _PACKAGE["source"]
_STAGES = _PACKAGE["stages"]
_MONTHS = {name.lower(): i for names in (calendar.month_name,calendar.month_abbr)
           for i,name in enumerate(names) if i}


class Group(NamedTuple):
    period: str
    state: str
    orders: int
    sales: int
    items: int
    eligible: int
    late: int
    seconds: int
    median: float | None
    p90: float | None

    @property
    def rate(self):
        return self.late / self.eligible if self.eligible else None

    @property
    def label(self):
        return _STATES.get(self.state, "Brazil")


_INDEX = {(row[0],row[1]): Group(*row) for row in _PACKAGE["groups"]}
_PERIODS = sorted(p for p,s in _INDEX if not s and len(p) == 7)


def _fold(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _parse_states(question):
    names = {_fold(v): k for k,v in _STATES.items()}
    names.update({"rio": "RJ", "federal district": "DF", "sao paulo state": "SP"})
    tokens = sorted([*names, *(k.lower() for k in _STATES)], key=len, reverse=True)
    q = _fold(question)
    found = []
    for m in re.finditer(r"\b(" + "|".join(tokens) + r")\b", q):
        name = m.group()
        if name in ("go","to","am") and not re.search(r"\b"+name.upper()+r"\b", question):
            continue
        code = names.get(name,name.upper())
        if code not in found:
            found.append(code)
    if len(found) > 2:
        raise ValueError("Choose one or two Brazilian states for a direct comparison.")
    if re.search(r"\b(?:us|usa|uk|india|canada|europe|northeast|southeast|southern|north|south|east|west|"
                 r"amazon|london|new york|california|florida|texas|boston|mexico|argentina|peru|germany|"
                 r"france|colombia|chile|spain|portugal|uruguay|australia|china|japan|paris|england)\b",q):
        raise ValueError("Delivery data covers Brazilian destination states only.")
    if re.search(r"\b(?:brazilian states?|brazil|national|all states|across states|countrywide)\b",q):
        return found
    if not found and re.search(r"\b(?:in|for|from)\s+(?:the\s+)?(?![A-Z]{2,}\b(?:\s+orders)?$)[A-Z][a-z]+\b",question):
        unknown = re.search(r"\b(?:in|for|from)\s+(?:the\s+)?([A-Z][a-z]+)\b",question)
        if unknown and unknown[1].lower() not in {*_MONTHS, "olist", "brazil", "march"}:
            raise ValueError("Use a Brazilian destination state name or two-letter state code.")
    for code in re.findall(r"\b[A-Z]{2}\b",question):
        if code not in _STATES and code not in {"VS","BY","IN","OF","ON","AT","OR","IS","DO","WE","MY","IT"}:
            raise ValueError("That state code isn't available. Try RJ, SP or another Brazilian state.")
    return found


def _parse_periods(text):
    if re.search(r"\b(?:today|yesterday|live|current|this month|this year|last year|last month|"
                 r"q[1-4]|quarters?|weeks?|weekly|daily|weekends?|holidays?)\b|\d{4}-\d\d-\d",text):
        raise ValueError("Use one purchase month or year from September 2016 through August 2018.")
    years = re.findall(r"\b(?:19|20)\d{2}\b",text)
    consumed = set()
    periods = []
    pattern = r"\b(?:(\d{4})[-/](\d{1,2})|("+"|".join(_MONTHS)+r")\.?(?:\s+(\d{4}))?)\b"
    for m in re.finditer(pattern,text):
        if m[3] == "may" and not years and m.start()==0:
            continue
        year = m[1] or m[4] or (years[-1] if len(set(years)) == 1 else "")
        if not year:
            raise ValueError("Include the purchase year with the month, for example March 2018.")
        month = int(m[2]) if m[2] else _MONTHS[m[3]]
        periods.append(f"{year}-{month:02d}")
        consumed.add(year)
    periods.extend(y for y in years if y not in consumed)
    if any((p,"") not in _INDEX for p in periods):
        raise ValueError("No purchases for that period. Coverage spans September 2016 to August 2018, with no November 2016 rows.")
    return sorted(set(periods))


def _group(period,state):
    result = _INDEX.get((period,state))
    if result is None:
        raise ValueError("No delivered orders for that destination and purchase period. Broaden the filters.")
    return result


def _pct(value):
    return f"{value:.2%}" if value is not None else "N/A"


def _share(n,d):
    return f"{n/d:.1%}" if d else "N/A"


def _days(seconds):
    return f"{seconds / 86400:.2f}" if seconds is not None else "N/A"


def _rates(g):
    return {"State":g.state or "Brazil", "Delivered":g.orders, "Eligible":g.eligible,
            "Late":g.late, "Late rate":_pct(g.rate), "Excluded":g.orders-g.eligible}


def _finding(title, answer, note, rows):
    return {"title":title, "answer":answer, "note":note, "rows":rows}


def _overview(g):
    on_time = g.eligible - g.late
    rates = f"{g.late:,} of {g.eligible:,} eligible orders arrived late ({_pct(g.rate)})."
    answer = (f"{g.label} recorded {g.orders:,} delivered orders. {rates} "
              f"{_pct(on_time/g.eligible if g.eligible else None)} arrived on time. "
              f"{g.orders-g.eligible:,} orders lacked delivery dates.")
    note = ("An order was late if its delivery date fell after its estimated date. "
            "Missing dates exclude an order from delivery rates. Merchandise sales still include it.")
    rows = [{"Outcome":"On time","Orders":on_time,"Share of eligible":_pct(on_time/g.eligible if g.eligible else None)},
            {"Outcome":"Late","Orders":g.late,"Share of eligible":_pct(g.rate)},
            {"Outcome":"Missing delivery date","Orders":g.orders-g.eligible,"Share of eligible":"Excluded"}]
    return _finding("Delivery coverage",answer,note,rows)


def _compare(groups, all_states):
    rows = []
    for g in groups:
        rows.append({**_rates(g), "Share of late":_share(g.late,all_states.late),
                     "Share of eligible":_share(g.eligible,all_states.eligible)})
    focus = groups[0]
    answer = " ".join(f"{g.label} had {g.late:,} late deliveries out of {g.eligible:,} eligible ({_pct(g.rate)})."
                      for g in groups)
    answer += (f" Brazil's late rate was {_pct(all_states.rate)}. "
               f"{focus.label} accounted for {_share(focus.late,all_states.late)} of all late orders "
               f"and {_share(focus.eligible,all_states.eligible)} of eligible orders.")
    return _finding("Destination shares and rates", answer,
        f"Shares use all {all_states.late:,} late or {all_states.eligible:,} eligible orders in the same period. "
        f"The all-state late rate was {_pct(all_states.rate)}. Local rates use each state's eligible count.", rows)


def _priority(groups, all_states, q, minimum, threshold, limit):
    if all_states.rate is None:
        raise ValueError("There are no eligible orders to benchmark.")
    ref = threshold if threshold is not None else all_states.rate
    def gap(g):
        return g.late - ref * g.eligible
    rank, title = gap, "Late orders above benchmark"
    if threshold is None and re.search(r"\b(?:rate|rates|percentage|worst|highest risk)\b",q):
        rank, title = lambda g:g.rate, "Late rate"
    if threshold is None and re.search(r"\b(?:most|largest|highest|fewest|lowest|smallest)\s+(?:number of |count of |volume of )?(?:late orders|late deliveries|delays|delayed orders)\b",q):
        rank, title = lambda g:g.late, "Late order count"
    on_time = threshold is None and re.search(r"\bon[ -]time\b",q)
    if on_time:
        rank, title = lambda g:1-g.rate, "On-time rate"
    candidates = [g for g in groups if g.eligible >= minimum]
    if not candidates:
        raise ValueError(f"No state has {minimum:,} eligible orders in that selection. Try a lower minimum.")
    ascending = re.search(r"\b(?:lowest|fewest|smallest)\b",q) or ("worst" if on_time else "best") in q
    candidates.sort(key=rank, reverse=not ascending)
    top = candidates[0]
    rows = [{**_rates(g), "Gap in orders":f"{gap(g):+.1f}"} for g in candidates[:limit]]
    if on_time:
        for row, g in zip(rows, candidates):
            row["On-time rate"] = _pct(1-g.rate)
    answer = (f"{top.label} had {top.late:,} late deliveries from {top.eligible:,} eligible orders "
              f"({_pct(top.rate)}). That is {abs(gap(top)):,.1f} orders "
              f"{'above' if gap(top)>=0 else 'below'} a {_pct(ref)} benchmark.")
    if on_time:
        answer = f"The on-time rate in {top.label} was {_pct(1-top.rate)}. " + answer
    note = (f"Ranked by {title.lower()} among {len(candidates)} states with at least {minimum:,} eligible orders. "
            f"Gap = late count minus eligible orders × {'the selected rate' if threshold is not None else 'the all-state rate'}. "
            "This is a descriptive comparison. The gap does not estimate preventable delays.")
    return _finding(title,answer,note,rows)


def _trend(period,state,minimum,q):
    history = [_INDEX[m,state] for m in _PERIODS if m.startswith(period) and (m,state) in _INDEX]
    valid = [g for g in history if g.eligible >= minimum]
    if not valid:
        raise ValueError("No month meets the eligible order minimum. Try a broader period.")
    by_count = re.search(r"\b(?:most|highest|fewest|lowest)\s+(?:late orders|late deliveries|delays)\b",q)
    best = min if re.search(r"\b(?:lowest|fewest|best)\b",q) else max
    peak = best(valid,key=lambda g:g.late if by_count else g.rate)
    answer = (f"{peak.label} had its {'lowest' if best is min else 'highest'} monthly "
              f"{'late count' if by_count else 'late rate'} in {peak.period}. "
              f"{peak.late:,} of {peak.eligible:,} eligible deliveries were late ({_pct(peak.rate)}).")
    rows = [{"Month":g.period, "Eligible":g.eligible,"Late":g.late,"Late rate":_pct(g.rate),
             "Sample":"Included" if g.eligible>=minimum else "Small"} for g in history]
    return _finding("Monthly delivery performance",answer,
        f"Purchase months with fewer than {minimum:,} eligible deliveries remain visible but are excluded from ranking. "
        "Boundary months may be incomplete. Missing months have no delivered orders.",rows)


def _change(periods,state):
    if len(periods)!=2 or len(periods[0])!=len(periods[1]):
        raise ValueError("Specify two purchase months or two years to compare.")
    base,nxt = [_group(p,state) for p in periods]
    if not base.eligible or not nxt.eligible:
        raise ValueError("Both periods need eligible deliveries to separate rate and volume effects.")
    volume = (nxt.eligible-base.eligible)*base.rate
    delta = nxt.late-base.late
    rate = delta-volume
    answer = (f"{nxt.label} saw its late rate move from {_pct(base.rate)} to {_pct(nxt.rate)}. Late orders changed by {delta:+,} "
              f"({base.late:,} to {nxt.late:,}). Volume accounts for {volume:+,.1f} and the rate change for {rate:+,.1f} orders.")
    note = ("Volume effect = change in eligible count × baseline late rate. Rate effect = new eligible count × change in rate. "
            "This decomposition describes the change and cannot establish its cause.")
    if min(base.eligible,nxt.eligible)<30:
        note += " At least one period has fewer than 30 eligible orders."
    rows = [{"Period":g.period, **_rates(g)} for g in (base,nxt)]
    return _finding("Volume and rate effects",answer,note,rows)


def _duration(groups):
    top = groups[0]
    def mean(g):
        return _days(g.seconds/g.eligible if g.eligible else None)
    answer = (f"{top.label} deliveries took a median {_days(top.median)} days. The 90th percentile "
              f"was {_days(top.p90)} days and the mean was {mean(top)} days.")
    rows = [{"State":g.state or "Brazil", "Eligible":g.eligible, "Mean days":mean(g),
             "Median days":_days(g.median),"P90 days":_days(g.p90)} for g in groups]
    if len(groups)==2:
        other=groups[1]
        answer+=f" {other.label} had a median {_days(other.median)} days and p90 {_days(other.p90)} days."
    return _finding("Days from purchase to delivery",answer,
        "Eligible deliveries only. Elapsed seconds are divided by 86,400. Percentiles use linear interpolation on order durations.", rows)


def _sales(groups):
    top = groups[0]
    answer = (f"{top.label} recorded {top.sales/100:,.2f} in merchandise sales from {top.orders:,} delivered "
              f"orders and {top.items:,} items. Average order value was {top.sales/100/top.orders:,.2f}.")
    rows = [{"State":g.state or "Brazil","Sales":f"{g.sales/100:,.2f}", "Orders":g.orders, "Items":g.items,
             "Order value":f"{g.sales/100/g.orders:,.2f}", "Items/order":f"{g.items/g.orders:.2f}"} for g in groups]
    if len(groups)==2:
        other=groups[1]
        answer+=f" {other.label} had sales of {other.sales/100:,.2f} and an average order value of {other.sales/100/other.orders:,.2f}."
    return _finding("Merchandise and basket size",answer,
        "Source monetary units, excluding freight. Average order value = merchandise sales divided by delivered orders, including orders with missing delivery dates.", rows)


def _delays(period,state):
    points = [(m,n,median,p90) for m,r,label,stage,n,_,_,median,p90 in _STAGES
              if r==(state or "all") and stage=="promisedToActual" and label=="late" and m.startswith(period) and n]
    if not points:
        return None
    rows = [{"Month":m,"Late deliveries":n,"Median days late":_days(median),"P90 days late":_days(p90)}
            for m,n,median,p90 in points]
    medians = [item[2] for item in points]
    if len(medians)==1:
        answer = f"Late deliveries arrived a median {_days(medians[0])} days after the promised timestamp."
    else:
        answer = (f"Among late deliveries in {_STATES.get(state,'Brazil')}, monthly median delays ranged "
                  f"from {_days(min(medians))} to {_days(max(medians))} days.")
    return _finding("Time past the promise",answer,
        "Elapsed time after the estimated timestamp, limited to late deliveries. Monthly medians cannot be pooled into a single median.",rows)


def _stage(period,state):
    if len(period)!=7:
        raise ValueError("Stage evidence is available for one purchase month at a time. Try March 2018.")
    g = _group(period,state)
    names={"purchaseToApproval":"Purchase to approval","approvalToHandoff":"Approval to handoff",
           "handoffToDelivery":"Handoff to delivery","promisedToActual":"Promise to arrival"}
    rows, differences = [], []
    groups = {(s,o):(n,missing,bad,median,p90) for m,r,o,s,n,missing,bad,median,p90 in _STAGES
              if m==period and r==(state or "all")}
    for stage,name in names.items():
        for label,outcome in (("Late","late"), ("On time","onTime")):
            n,missing,bad,median,p90 = groups.get((stage,outcome),(0,0,0,None,None))
            rows.append({"Stage":name,"Outcome":label,"Valid":n,"Missing":missing,"Reversed":bad,
                         "Median days":_days(median),"P90 days":_days(p90)})
        x,y = (groups.get((stage,o),(0,0,0,None,None))[3] for o in ("late","onTime"))
        if stage!="promisedToActual" and x is not None and y is not None:
            differences.append((x-y,name,x,y))
    if not differences:
        raise ValueError("Both late and on-time deliveries need valid timestamps for a stage comparison. Try another month.")
    diff,name,x,y = max(differences,key=lambda v:abs(v[0]))
    return _finding("Delivery stages",
        f"In {g.label}, {name.lower()} had the largest median gap. Late orders took {_days(x)} days versus {_days(y)} on time "
        f"({diff/86400:+.2f} days).",
        "Stage-specific valid observations from public Olist v2. Reversed or missing times are excluded. Promise to arrival is signed and excluded from the ranking. Gaps do not establish causation.",rows)



def analyse(goal: str, question: str) -> dict:
    """Route only to registered aggregate calculations. Never evaluate user code."""
    if goal not in PROMPTS or not isinstance(question,str) or not question.strip():
        raise ValueError("Ask about delivery rates, state priorities, trends, stages or merchandise sales.")
    q = _fold(question)
    if re.search(r"\b(?:profits?|margin|refunds?|returns?|returned|credits?|net sales|net revenue|"
                 r"cancell?ed|cancellations?|retention|customers?|shoppers?|buyers?|bought again|"
                 r"addresses|zipcode|cities|city|forecast|predic\w*|savings?|costs?|freight|individual|"
                 r"sellers?|order ids?|raw data|couriers?|carrier names?|products?|categories|payments?)\b",q):
        raise ValueError("This analyst uses aggregated delivered orders. Try destination states, purchase periods, delivery stages or sales.")
    if re.search(r"\b(?:\d+(?:\.\d+)?|an?|one|two|three|four|five|six|seven|eight|nine|ten)\s*[- ]?(?:days?|hours?|minutes?)\b",q):
        raise ValueError("Custom delay windows are unavailable. Ask for the late rate or median delivery time.")
    if re.search(r"\b(?:root causes?|causes? of (?:the )?(?:late|delayed|delivery|shipping|delays)|who (?:caused|is responsible))\b", q):
        raise ValueError("These data cannot establish causes. Compare delivery stages or ask how order volume and the late rate changed.")
    if re.search(r"\b(?:p(?:[1-4]\d|[5-9][1-9]|[6-8]0)|(?:95|99)th)\b",q):
        raise ValueError("The available duration statistics are mean, median and 90th percentile.")
    states = _parse_states(question)
    periods = _parse_periods(q)
    # Keep state and time questions on the appropriate metric when wording is ambiguous.
    alias_comparison = re.search(r"\b(?:compare|vs|versus|against)\b",q) and len(states)==2
    asks_lateness = re.search(r"\b(?:how late|late rate|late delivery rate|share of late)\b",q)
    delivery_days = re.search(r"\b(?:days|duration|p90|median|transit|handoff|approval|promise|stage)\b",q)
    order_value = re.search(r"\b(?:average (?:order|basket) value|average value of (?:an? |each )?order|aov|sales per order)\b",q)
    if order_value or re.search(r"\b(?:sales|revenue|merchandise)\b",q):
        goal = "sales"
    elif re.search(r"\b(?:how long|delivery times?|fastest|slowest)\b",q) and not re.search(
            r"\b(?:stage|transit|handoff|approval|promise|delay|late)\b",q):
        goal = "duration"
    elif len(periods)==1 and len(periods[0])==7 and re.search(r"\bwhat (?:happened|changed)\b",q):
        goal="change"
    elif len(periods)<2 and len(states)<2 and re.search(
            r"\bhow many (?:orders|deliveries) (?:were|arrived) late\b|\bmet the promised date\b",q):
        goal = "overview"
    elif states and re.search(r"\b(?:national|brazil|all states)\b",q) and not re.search(r"\b(?:above|gap|benchmark|target)\b",q):
        goal="comparison"
    elif not delivery_days and goal not in ("sales","priority") and (alias_comparison or asks_lateness):
        if len(periods)<2 and goal not in ("trend","change"):
            goal = "comparison" if states else "overview"
    elif len(states)==2 and goal in ("duration","stages") and not delivery_days:
        goal="comparison"
    minimum_match = re.search(r"\b(?:at least|min(?:imum)?(?: of)?|over|more than|above)\s+([\d,]+)(?=\s+(?:eligible|orders|deliveries))",q)
    floor = int(minimum_match[1].replace(",","")) if minimum_match else None
    if floor and minimum_match.group().startswith(("over","more than","above")):
        floor += 1
    top = re.search(r"\btop\s+(\d+)\b",q)
    limit = min(int(top[1]),27) if top else 27
    if floor==0 or not limit:
        raise ValueError("Use a positive sample minimum and number of states.")
    thresholds = re.findall(r"(-?\d+(?:\.\d+)?)\s*(?:%|percent\b)",q)
    if len(thresholds)>1:
        raise ValueError("Specify a single percentage benchmark.")
    threshold = float(thresholds[0])/100 if thresholds else None
    if threshold is not None:
        if not 0 <= threshold <= 1:
            raise ValueError("The benchmark must be between 0% and 100%.")
        if goal not in ("overview","priority","comparison"):
            raise ValueError("A percentage benchmark applies to state priority comparisons.")
        goal = "priority"
    if len(periods)==2 and goal in ("overview","comparison","change","trend"):
        goal="change"
    if len(periods)>1 and goal!="change":
        raise ValueError("Choose one period for this analysis, or compare two periods by late-order change.")
    if len(states)>1 and goal in ("change","trend","stages"):
        raise ValueError("Choose one state for a timeline or stage comparison.")
    if floor and goal not in ("trend","priority","duration"):
        raise ValueError("A sample minimum applies to state rankings and monthly trends.")
    if top and goal not in ("priority","duration","sales"):
        raise ValueError("Top-state rankings are available for delivery priority, duration and sales.")
    if goal=="stages" and not periods:
        periods=["2018-03"]
    if goal=="change":
        if not periods:
            periods = ["2018-02","2018-03"]
        elif len(periods)==1 and len(periods[0])==7:
            y,m = map(int,periods[0].split("-"))
            periods.insert(0,f"{y if m>1 else y-1}-{m-1 if m>1 else 12:02d}")
    period = periods[0] if periods else ""
    region = states[0] if states else ""
    all_states = _group(period,"")
    local = [_group(period,state) for state in states]
    scope = local or [all_states]
    candidates = local or [g for (p,s),g in _INDEX.items() if p==period and s]
    if goal=="overview":
        findings = [_overview(g) for g in scope]
        if local:
            findings.append(_compare(local,all_states))
        elif (period,"RJ") in _INDEX:
            findings.append(_compare([_group(period,"RJ")], all_states))
    elif goal=="comparison":
        if not local:
            local = [_INDEX[period,s] for s in ("RJ","SP") if (period,s) in _INDEX]
            if not local:
                raise ValueError("Choose a destination with delivered orders in this period.")
        findings = [_compare(local,all_states)]
        if "how late" in q:
            evidence = _delays(period,local[0].state)
            if evidence:
                findings[0]["answer"] += " " + evidence["answer"]
                findings.append(evidence)
    elif goal=="priority":
        findings = [_priority(candidates,all_states,q,floor or (1 if local else 30),threshold,limit)]
    elif goal=="trend":
        if len(period)==7:
            findings = [_overview(scope[0])]
        else:
            findings = [_trend(period,region,floor or 30,q)]
    elif goal=="change":
        findings = [_change(periods,region)]
        if "what happened" in q:
            findings.append(_overview(_group(periods[-1],region)))
    elif goal=="duration":
        rank = not local and (top or floor or re.search(r"\b(?:states?|destinations?|fastest|slowest)\b",q))
        if rank:
            scope = [g for g in candidates if g.eligible >= (floor or 30)]
            metric = (lambda g:g.p90) if "p90" in q else ((lambda g:g.seconds/g.eligible) if re.search(r"\b(?:mean|average)\b",q) else (lambda g:g.median))
            scope.sort(key=metric,reverse="fastest" not in q)
        if not scope or any(g.eligible<(floor or 1) for g in scope):
            raise ValueError("Insufficient eligible delivery times for this selection.")
        findings = [_duration(scope[:limit])]
        if rank:
            findings[0]["note"] += f" Minimum sample of {floor or 30} eligible orders."
    elif goal=="sales":
        rank = top or re.search(r"\b(?:states?|destinations?|most|highest|lowest|rank|least|fewest)\b",q)
        if rank and (not local or len(local)>1):
            metric = (lambda g:g.sales/g.orders) if order_value else (lambda g:g.sales)
            ascending = re.search(r"\b(?:lowest|least|fewest)\b",q)
            scope = sorted(candidates,key=metric,reverse=not ascending)
        findings = [_sales(scope[:limit])]
    elif goal=="stages":
        findings = [_stage(period,region)]
        if "promise" in q:
            evidence = _delays(period,region)
            if evidence:
                findings.insert(0,evidence)
    label = " to ".join(periods) if periods else "September 2016 to August 2018"
    for f in findings:
        f["note"] += f" Source: Olist v2, purchases in {label}. Boundary months may be incomplete."
    return {
        "summary": f"{label} · {findings[0]['answer']}",
        "findings": findings,
        "followups": [PROMPTS[k][0] for k in ("comparison","priority","change","stages","duration") if k!=goal][:3],
    }
