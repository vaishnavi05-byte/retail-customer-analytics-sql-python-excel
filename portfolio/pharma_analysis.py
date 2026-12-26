"""Recalculate quote policies from public product-level aggregates, never patient records."""
import calendar
import json
from pathlib import Path
import re

PROMPTS = {
    'overview': [
        'Which generic drug alerts deserve a supplier quote?',
        'Summarize the procurement findings and recommend a strategy.',
        'What is the business takeaway from this price review?',
        'How many Medicaid records were analyzed and what did the study find?'],
    'policies': [
        'Compare cost impact, Rx volume and price jump at 10 slots.',
        'Compare ranking policies at 7 slots per round.',
        'What percentage of costs was covered with 10 slots?',
        'Which policy wins with one slot?',
        'Simulate a review limit of 12 per round.',
        'How does coverage change at 5, 10 and 20 reviews?',
        'What is the hit rate for price jumps with 15 slots per round?',
        'How many of the selected alerts stayed elevated?',
        'Why did a perfect hit rate miss most of the dollars?'],
    'rounds': [
        'Which review date had the most alerts?',
        'How many alerts did we have in December 2025?',
        'What happened in February with 5 slots?',
        'Why were only 111 reviews completed instead of 120?',
        'Show cost coverage by month.',
        'How many products qualified in July?'],
    'shortlist': [
        'Which ten drugs would you flag on December 31?',
        'Show the latest quote shortlist with prices and ranks.',
        'Why did aprepitant rank second by dollar impact?',
        'What were the five biggest percentage increases?',
        'Which drug had the largest percent price increase?',
        'Compare tablet and capsule exposure in the open queue.'],
    'quantities': [
        'How would using reported units change the shortlist?',
        'What happens to coverage with a different quantity mix?',
        'Which products leave the top ten under unit shares?',
        'What is the unit mix rank of aprepitant?'],
    'sensitivity': [
        'Does the recommendation survive removing the busiest review?',
        'What if we exclude February?',
        'Is the result robust to leaving out one month at a time?',
        'Show the range of coverage across the sensitivity checks.'],
    'method': [
        'What data and assumptions underpin the analysis?',
        'How do you calculate the 5% alert threshold and cost coverage?',
        'What does an unavailable or open alert mean?',
        'How are Medicaid records deduplicated and suppressed prices handled?',
        'Where do the price benchmarks come from?',
        'How much money did this save?']
}

DATA = json.loads((Path(__file__).parent / 'data/pharma.json').read_text(encoding='utf-8'))
AUDIT = DATA['audit']
META = DATA['sources']
DAYS = tuple(DATA['rounds'])
FINAL = DAYS[-1]
RULES = ('Cost impact', 'Rx volume', 'Price jump')
SOURCE = 'CMS 2025 NADAC and revised 2024 SDUD. Public aggregate records only.'
MODEL = 'Each round models 10,000 fills of 30 units, weighted by 2024 prescription shares. Exposure is not negotiated savings.'
WEEK = 'Coverage = selected modeled extra cost ÷ all modeled extra cost for alerts still ≥5% above baseline after 28 days.'
WORDS = 'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
MONTHS = {label.lower(): n for n in range(1, 13) for label in (calendar.month_name[n], calendar.month_abbr[n])}
MONTHS['sept'] = 9


def _event(record, day):
    ndc, base, price, later, *ranks = record
    name, form, scripts = DATA['products'][ndc]
    units = META['fillsPerRound'] * META['unitsPerFill'] * scripts / AUDIT['historical_scripts']
    elevated = later is not None and later * 100 >= (100 + META['alertPercent']) * base
    return dict(ndc=ndc, name=name, form=form, ranks=ranks, base=base, price=price, day=day,
                elevated=elevated, priced=later is not None, rise=(price / base - 1) * 100,
                impact=(price - base) * units / META['ticksPerDollar'],
                amount=(later - base) * units / META['ticksPerDollar'] if elevated else 0.0)


EVENTS = {day: [_event(row, day) for row in rows] for day, rows in DATA['rounds'].items()}


def score(days, k, policy=0):
    events = [e for d in days for e in EVENTS[d]]
    chosen = [e for e in events if e['ranks'][policy] <= k]
    pool = sum(e['amount'] for e in events)
    captured = sum(e['amount'] for e in chosen)
    hits, priced = sum(e['elevated'] for e in chosen), sum(e['priced'] for e in chosen)
    return dict(reviews=len(chosen), elevated=hits, priced=priced, captured=captured, pool=pool,
                pct=100 * captured / pool if pool else None, hit=100 * hits / priced if priced else None)


def _finding(title, answer, note, rows):
    return dict(title=title, answer=answer, note=note, rows=rows[:30])


def _slots(n):
    return f"{n} slot{'s' if n != 1 else ''}"


def _limits(question):
    # Keep dates, NDCs, aggregate totals and dosages out of the capacity parser.
    num = r'(?:\d{1,3}|' + '|'.join(WORDS) + r'|thirty)'
    series = num + r'(?:(?:\s*(?:,|or|and|vs\.?|versus|/)\s*(?:and\s+)?)' + num + r')*'
    slots = r'(?:slots?|quotes?|reviews?|checks?|selections?|alerts?|products?|drugs?)'
    text = re.sub(r'\b(?:111|221|56|120|129|982|3,?123)\s+(?:reviews?|alerts?)\b(?! per round)', '', question)
    values = []
    for pattern in (rf'\b({series})\s*(?:-\s*)?{slots}\b',
                    rf'\b({num})\s+(?:biggest|largest|highest|most expensive)\b',
                    rf'\b(?:top|limit(?: of)?|capacity(?: of)?|slots? (?:of|to)|reviewing)\s+({series})\b',
                    rf'\b(?:at|compare|with)\s+({series})\b(?!\s*(?:%|mg|days?|weeks?|months?|rounds?))'):
        for group in re.findall(pattern, text):
            for token in re.findall(rf'\b{num}\b', group):
                v = int(token) if token.isdigit() else (30 if token == 'thirty' else WORDS.index(token)+1)
                if not 1 <= v <= 30:
                    raise ValueError('Choose 1 to 30 slots per four-week round.')
                if v not in values:
                    values.append(v)
    if len(values) > 10:
        raise ValueError('Compare up to ten limits at once.')
    return values or [10]


def _dates(question):
    iso = re.findall(r'\b\d{4}-\d\d-\d\d\b', question)
    months = re.findall(r'\b(?:' + '|'.join(MONTHS) + r')\b', question)
    if len(iso) + len(months) > 1:
        raise ValueError('Choose one review date, or ask for all twelve completed rounds.')
    candidates = iso
    if months:
        month = months[0]
        match = re.search(r'\b' + month + r'\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\s+(?:slots|reviews|quotes|alerts))', question)
        reverse = re.search(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+' + month + r'\b', question)
        number = int((match or reverse).group(1)) if match or reverse else None
        candidates = [d for d in DAYS if int(d[5:7]) == MONTHS[month] and (not number or int(d[-2:]) == number)]
    if (months and not candidates) or any(day not in DAYS for day in candidates):
        raise ValueError('There is no round on that date. Use a month in 2025, or ask for the list of review dates.')
    return candidates


def _policy(q):
    if 'cost impact' in q and ('price jump' in q or 'rx volume' in q):
        return 0
    if re.search(r'(?:percent(?:age)?|%) (?:price )?(?:increase|rise|jump|change|growth)|price jump|'
                 r'(?:largest|biggest|highest) (?:price )?(?:rise|increase)|by percent(?:age)?\b|growth rank', q):
        return 2
    if re.search(r'rx volume|prescription volume|most prescriptions|highest volume', q):
        return 1
    return 0


def _alert_counts(dates):
    rows = [{'Review date': d, 'Alerts': len(EVENTS[d]),
             'Round': 'Open' if d == FINAL else 'Completed'} for d in dates]
    total = sum(row['Alerts'] for row in rows)
    period = '2025' if len(dates) > 2 else 'December 2025' if len(dates) == 2 else dates[0]
    summary = f"{period} had {total:,} qualifying alert{'s' if total != 1 else ''}."
    if FINAL in dates:
        completed = total - len(EVENTS[FINAL])
        if completed:
            summary += f' {completed:,} were in completed rounds.'
        summary += f' The {len(EVENTS[FINAL])} alerts on December 31 remain open and are excluded from coverage.'
    return summary, [_finding('Qualifying alerts by review date',
                              'Count every package-level price rise of at least 5% before applying a review limit.',
                              'Source: results/signals.csv. A product may trigger alerts in more than one round.', rows)]


def _compare(days, limits, q):
    rows = []
    for k in limits:
        for i, rule in enumerate(RULES):
            s = score(days, k, i)
            rows.append({'Slots': k, 'Rule': rule, 'Reviewed': s['reviews'], 'Elevated': s['elevated'],
                         'Hit rate': f"{s['hit']:.2f}%", 'Covered': f"${s['captured']:,.2f}",
                         'Coverage': f"{s['pct']:.2f}%"})
    period = days[0] if len(days) == 1 else '12 completed rounds in 2025'
    focus = _policy(q)
    items = [r for r in rows if r['Rule'] == RULES[focus]]
    if len(limits) == 1:
        best = max(float(row['Coverage'][:-1]) for row in rows)
        leaders = [r['Rule'] for r in rows if float(r['Coverage'][:-1]) == best]
        r = items[0]
        summary = (f"{r['Rule']} covered {r['Coverage']} of modeled extra cost at {_slots(r['Slots'])} per round "
                   f"({period}). At follow-up, {r['Elevated']} of {r['Reviewed']} selected "
                   f"{'alerts were' if r['Reviewed'] != 1 else 'alert was'} still elevated ({r['Hit rate']} hit rate).")
        if len(leaders) == len(RULES):
            summary += ' All three rankings tied on coverage.'
        else:
            others = [f"{row['Rule']} covered {row['Coverage']}" for row in rows if row != r]
            summary += ' ' + ' and '.join(others) + '.'
    else:
        summary = f"{RULES[focus]} coverage across {period} was " + ', '.join(
            f"{r['Coverage']} at {_slots(r['Slots'])}" for r in items) + '.'
    note = WEEK + ' Hit rate = elevated ÷ selected alerts with follow-up. Source: results/signals.csv.'
    finding = _finding('Quote policy comparison',
                       f"All three rules draw from the same ${s['pool']:,.2f} modeled cost pool. {MODEL}", note, rows)
    return summary, [finding]


def _monthly(day, k, q):
    idx = _policy(q)
    days = [day] if day else DAYS[:-1]
    summary, found = _compare(days, [k], q)
    rows = []
    for d in days:
        s = score([d], k, idx)
        rows.append({'Review date': d, 'Alerts': len(EVENTS[d]), 'Reviewed': s['reviews'],
                     'Elevated': s['elevated'], 'Covered': f"${s['captured']:,.2f}",
                     'Coverage': f"{s['pct']:.2f}%"})
    busiest = max(rows, key=lambda row: row['Alerts'])
    short = [r for r in rows if r['Reviewed'] < k]
    if day:
        count = len(EVENTS[day])
        summary = f"{day} had {count:,} qualifying alert{'s' if count != 1 else ''}. " + summary
    else:
        summary = (f"{busiest['Review date']} was busiest with {busiest['Alerts']:,} alerts. "
                   f"At {_slots(k)} per round, each rule made {sum(r['Reviewed'] for r in rows)} reviews.")
    if short:
        summary += f" On {short[0]['Review date']}, only {short[0]['Alerts']} alert qualified, leaving {_slots(k-short[0]['Alerts'])} unused."
    if day:
        return summary, found
    return summary, [_finding(f'{RULES[idx]} by review date', f'Up to {_slots(k)} per round. {MODEL}',
                              WEEK + ' December 31 remains open and is excluded.', rows)]


def _shortlist(day, k, q):
    day = day or FINAL
    idx = _policy(q)
    events = sorted(EVENTS[day], key=lambda e: e['ranks'][idx])
    chosen = events[:k]
    scope = f'{day} · {RULES[idx]} · up to {_slots(k)}'
    ndcs = re.findall(r'\b\d{11}\b', q)
    drugs = {e['name'].split()[0].lower() for e in events if len(e['name'].split()[0]) >= 4}
    names = set(re.findall(r'[a-z]+(?:-[a-z]+)*', q)) & drugs
    if ndcs or names:
        chosen = [e for e in events if e['ndc'] in ndcs or e['name'].split()[0].lower() in names]
        scope = f'{day} · matching products across all {len(events)} alerts'
    elif 'tablet' in q and 'capsule' not in q:
        chosen = [e for e in chosen if e['form'] == 'Tablet']
        scope += ' · tablets within this shortlist'
    elif 'capsule' in q and 'tablet' not in q:
        chosen = [e for e in chosen if e['form'] == 'Capsule']
        scope += ' · capsules within this shortlist'
    if not chosen:
        raise ValueError(f'No matching alerts in that selection for {day}. Try another date or a different limit.')
    total = sum(e['impact'] for e in chosen)
    first = chosen[0]
    quantity = 'One product accounts' if len(chosen) == 1 else f'{len(chosen)} products account'
    summary = (f"{scope}. {first['name']} rose {first['rise']:.2f}% and ranked #{first['ranks'][0]} "
               f"by cost impact and #{first['ranks'][2]} by percentage rise. "
               f"{quantity} for ${total:,.2f} in modeled extra cost on the review date.")
    if day == FINAL:
        summary += ' The last round has no follow-up in 2025.'
    rows = [{'Product': e['name'], 'NDC': e['ndc'], 'Prior': f"${e['base']/100000:.5f}",
             'Price': f"${e['price']/100000:.5f}", 'Rise': f"{e['rise']:.2f}%",
             'Impact': f"${e['impact']:.2f}", 'Cost rank': e['ranks'][0], 'Rx rank': e['ranks'][1],
             'Jump rank': e['ranks'][2]} for e in chosen]
    notes = 'Impact = change in unit price over 28 days × modeled units. All ranks are within the full round. Verify local orders and contracts before asking for quotes.'
    found = [_finding('Products to investigate', MODEL, notes, rows)]
    if 'tablet' in q and 'capsule' in q:
        split = [{'Form': form, 'Impact': f"${sum(e['impact'] for e in chosen if e['form'] == form):,.2f}"}
                 for form in ('Tablet', 'Capsule')]
        found.insert(0, _finding('By dosage form', scope, 'Subtotals cover this selection only.', split))
    return summary, found


def _quantities():
    mix = DATA['unitMix']
    changes = DATA['rankChanges']
    both = sum(r['list_membership'] == 'Both' for r in changes)
    rows = [{'Ranking': r['ranking'], 'Reviews': int(r['reviews']), 'Covered': f"${float(r['captured_usd']):,.2f}",
             'Coverage': f"{float(r['coverage_pct']):.2f}%"} for r in mix]
    impact = [{'Product': r['product'], 'Rx mix rank': int(r['impact_rank']),
               'Unit mix rank': int(r['unit_mix_rank']), 'Shortlist': r['list_membership']} for r in changes]
    summary = (f"With reported units as the scoring mix, ranking by unit shares covered {rows[0]['Coverage']} versus "
               f"{rows[1]['Coverage']} for the original cost ranking. {both} of 10 products stayed on the December 31 shortlist.")
    return summary, [
        _finding('Quantity sensitivity', 'All rules use the same 300,000 units per round. Only the allocation changes.',
                 'Source: results/unit_mix.csv. Compare within this scenario because its cost pool changes.', rows),
        _finding('Shortlist changes', 'Aprepitant fell from second to 38th. Check actual purchase volumes before ordering.',
                 'Source: results/shortlist_change.csv. The table includes either top-ten list.', impact)]


def _sensitivity(day, k):
    days = DAYS[:-1]
    results = []
    for omit in ([day] if day else days):
        remaining = [d for d in days if d != omit]
        values = [score(remaining, k, i)['pct'] for i in range(3)]
        results.append({'Omitted': omit, **{r: v for r, v in zip(RULES, values)}})
    wins = sum(row['Cost impact'] > max(row['Rx volume'], row['Price jump']) for row in results)
    coverage = [r['Cost impact'] for r in results]
    if day:
        summary = f"Omitting {day}, cost impact covers {coverage[0]:.2f}% with {_slots(k)} per round."
    else:
        summary = (f"Cost impact led in {wins} of {len(results)} checks with {_slots(k)} per round. "
                   f"Its coverage ranged from {min(coverage):.2f}% to {max(coverage):.2f}%.")
    rows = [{'Omitted': r['Omitted'], **{key: f'{r[key]:.2f}%' for key in RULES}} for r in results]
    return summary, [_finding('Leave one round out', 'Each row drops one date and pools the remaining eleven rounds.',
                              WEEK + ' This is a sensitivity check, not a forecast.', rows)]


def _method():
    count = AUDIT['nadac_rows'] + AUDIT['sdud_rows']
    rows = [{'Measure': label, 'Count': f'{AUDIT[key]:,}'} for label, key in [
        ('2024 utilization rows', 'sdud_rows'), ('National rows', 'national_rows'),
        ('Suppressed national rows', 'suppressed_rows'), ('Disclosed national rows', 'disclosed_rows'),
        ('2025 benchmark rows', 'nadac_rows'), ('January products', 'products'),
        ('Missing package observations', 'absent_anchor_dates')]]
    return (f"{count:,} public CMS rows feed a fixed basket of {AUDIT['products']:,} products. "
            'A rise of at least 5% over 28 days triggers an alert. The same package is checked 28 days later against the original baseline.',
            [_finding('From source files to alerts',
                      'Use disclosed national records once. Match the January description and track its highest-volume package throughout 2025. Rank ties go to the lower NDC.',
                      SOURCE + ' See data/processed/audit.json and sql/02_review.sql.', rows),
             _finding('Follow-up and coverage', MODEL + ' Open means the next check falls outside 2025. Unavailable means the tracked package was absent.',
                      WEEK + ' Both missing categories are excluded from scoring.', [
                          {'State': 'Open', 'Alerts': len(EVENTS[FINAL])},
                          {'State': 'Unavailable', 'Alerts': sum(not e['priced'] for d in DAYS[:-1] for e in EVENTS[d])}])])


def analyse(goal: str, question: str) -> dict:
    if goal not in PROMPTS:
        raise ValueError('Choose a policy, monthly review, product shortlist or calculation question.')
    q = question.strip().lower()
    if not q or re.search(r'\b(?:patient|dosage advice|side effects?|clinical|diagnosis|forecast|predict|medicare|profit|rebates?|stock price|weather)\b', q):
        raise ValueError('This analysis covers public Medicaid prices, review policies and modeled exposure only.')
    if re.search(r'\b(?:19|20)\d{2}\b', q) and goal != 'method' and any(
            year != '2025' for year in re.findall(r'\b(?:19|20)\d{2}\b', q)):
        raise ValueError('Only 2025 reviews are available. 2024 utilization supplies the weights.')
    if re.search(r'\b(?:threshold|cutoff|trigger)\b', q) and any(float(v) != 5 for v in re.findall(r'(\d+(?:\.\d+)?)\s*(?:%|percent)', q)):
        raise ValueError('The published alert set uses a fixed 5% threshold.')
    if re.search(r'\b(?:q[1-4]|quarter|quarterly|weekly|state by state|by state|by region)\b', q):
        raise ValueError('Use one 2025 review date or all completed rounds. The weights are national aggregates.')
    if re.search(r'\b(?:\d{1,3}(?:,\d{3})*|\d+)\s+(?:prescriptions|fills|units)\s+per\b', q):
        raise ValueError('The model fixes 10,000 fills at 30 units per fill. Try varying the review limit instead.')
    if re.search(r'\b(?:sav(?:e|es|ed|ing|ings)|discounts?|money back)\b', q):
        return dict(
            summary='Actual savings were not observed. The analysis measures modeled cost coverage, which cannot tell us how much a supplier would have charged.',
            findings=[_finding('What the public data support',
                'The available benchmark and utilization figures show the share of elevated costs a buyer could investigate. Measuring realized savings would require actual quotes, invoices and quantities.',
                SOURCE, [])],
            followups=[PROMPTS['policies'][0], PROMPTS['method'][0], PROMPTS['quantities'][0]])
    dates, limits = _dates(q), _limits(q)
    day = dates[0] if dates else None
    wants_counts = (re.search(r'how many (?:price )?alerts|number of (?:price )?alerts|alert count|total alerts', q)
                    and not re.search(r'selected|reviewed|elevated|unavailable|stayed|slots?|below|open|priced', q))
    if re.search(r'which (?:drug|product|medicine)\b', q) and _policy(q) == 2:
        goal, limits = 'shortlist', [1]
    if re.search(r'\b(exclude|excluding|omit|omitting|drop|without|leaving out)\b', q) and day:
        goal = 'sensitivity'
    if goal == 'sensitivity' and 'busiest' in q:
        day = max(DAYS[:-1], key=lambda d: len(EVENTS[d]))
    if day == FINAL and goal not in ('shortlist', 'quantities', 'method'):
        if re.search(r'coverage|hit rate|exclude|omit', q):
            raise ValueError('December 31 has no follow-up. Use December 3 for the last scored round.')
        goal = 'shortlist'
    if len(limits) > 1 and goal not in ('policies', 'overview', 'rounds'):
        raise ValueError('Choose one limit for this analysis or compare multiple limits by policy.')
    if wants_counts:
        summary, findings = _alert_counts(dates or DAYS)
    elif goal == 'quantities':
        if limits != [10] or day not in (None, FINAL):
            raise ValueError('The unit-mix check covers ten slots across all completed rounds and the December 31 shortlist.')
        summary, findings = _quantities()
    elif goal == 'sensitivity':
        summary, findings = _sensitivity(day, limits[0])
    elif goal == 'shortlist':
        summary, findings = _shortlist(day, limits[0], q)
    elif goal == 'method':
        summary, findings = _method()
    elif goal == 'rounds' and len(limits) == 1:
        summary, findings = _monthly(day, limits[0], q)
    else:
        if limits == [10] and re.search(r'limits|capacities|different (?:slot|review)|changing (?:the )?(?:capacity|limit)', q):
            limits = [5, 10, 20]
        summary, findings = _compare([day] if day else DAYS[:-1], limits, q)
        if goal == 'overview':
            recommendation = 'Prioritize dollar impact, then verify purchase quantities and supplier terms. ' if not day else ''
            summary = recommendation + summary
            findings[0]['note'] += f" {AUDIT['sdud_rows']+AUDIT['nadac_rows']:,} public records underpin this comparison."
    if not wants_counts and len(dates) == 2 and goal in ('policies','rounds','overview'):
        summary += ' December 3 is the only completed December round. December 31 has no follow-up.'
    followups = [PROMPTS[key][0] for key in ('policies', 'rounds', 'shortlist', 'quantities', 'sensitivity') if key != goal]
    return dict(summary=summary, findings=findings, followups=followups[:3])
