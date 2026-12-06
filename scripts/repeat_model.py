"""Train and evaluate repeat propensity on chronological UCI invoice snapshots."""

from collections import defaultdict
from datetime import datetime, timedelta
import json
from math import ceil, log1p
from pathlib import Path
import sqlite3


ROOT = Path(__file__).resolve().parents[1]
CUTOFFS = {name: datetime.fromisoformat(date) for name, date in (
    ('train', '2011-03-01'), ('validation', '2011-06-01'), ('test', '2011-09-01'))}
HORIZON = timedelta(days=90)
SEED = 42


def invoice_histories(database):
    result = defaultdict(list)
    with sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True) as db:
        for customer, start, end, sales, lines in db.execute('''
            SELECT customer_id, invoice_date, invoice_end_timestamp, sales_pence, line_count
            FROM v_invoices WHERE customer_id IS NOT NULL AND sales_pence > 0
            ORDER BY customer_id, invoice_date, invoice_no'''):
            result[customer].append((datetime.fromisoformat(start), datetime.fromisoformat(end), sales, lines))
    return result


def snapshot(histories, cutoff):
    features, labels = [], []
    for invoices in histories.values():
        past = [entry for entry in invoices if entry[1] < cutoff]
        if not past:
            continue
        recent = [entry for entry in past if entry[1] >= cutoff - timedelta(days=30)]
        recency = (cutoff - max(entry[1] for entry in past)).total_seconds() / 86400
        features.append((recency, len(past), sum(entry[2] for entry in past),
                         len(recent), sum(entry[2] for entry in recent),
                         sum(entry[3] for entry in past) / len(past)))
        labels.append(int(any(cutoff <= entry[0] < cutoff + HORIZON for entry in invoices)))
    return features, labels


def evaluate(histories):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix,
                                 f1_score, precision_score, recall_score, roc_auc_score)
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    parts = {name: snapshot(histories, cutoff) for name, cutoff in CUTOFFS.items()}
    transformed = {name: [[log1p(v) for v in row] for row in x] for name, (x, _) in parts.items()}
    models = {
        'Logistic regression': make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED)),
        'Random forest': RandomForestClassifier(n_estimators=200, max_depth=5, min_samples_leaf=20,
                                                random_state=SEED, n_jobs=1),
    }
    validation_labels = parts['validation'][1]
    validation_scores, validation_ap = {}, {}
    for name, model in models.items():
        model.fit(transformed['train'], parts['train'][1])
        validation_scores[name] = model.predict_proba(transformed['validation'])[:, 1]
        validation_ap[name] = float(average_precision_score(validation_labels, validation_scores[name]))
    chosen = max(models, key=validation_ap.__getitem__)
    thresholds = [i / 100 for i in range(5, 96)]
    threshold = max(thresholds, key=lambda t: f1_score(validation_labels, validation_scores[chosen] >= t))

    x_test, y_test = parts['test']
    scores = models[chosen].predict_proba(transformed['test'])[:, 1]
    predicted = scores >= threshold
    prevalence = sum(y_test) / len(y_test)
    rule = [log1p(row[1]) - log1p(row[0]) for row in x_test]
    ranked = sorted(range(len(y_test)), key=lambda i: -scores[i])
    top = ranked[:ceil(len(ranked) / 10)]
    top_precision = sum(y_test[i] for i in top) / len(top)
    tradeoff = []
    for t in sorted({.2, .35, .5, .65, .8, threshold}):
        flag = scores >= t
        tradeoff.append(dict(threshold=t, predicted=int(sum(flag)),
                             precision=float(precision_score(y_test, flag, zero_division=0)),
                             recall=float(recall_score(y_test, flag))))
    deciles = []
    for k in range(10):
        ids = ranked[ceil(k * len(ranked) / 10):ceil((k + 1) * len(ranked) / 10)]
        observed = sum(y_test[i] for i in ids) / len(ids)
        deciles.append(dict(rank=k+1, customers=len(ids), observed=observed,
                            meanScore=float(sum(scores[i] for i in ids) / len(ids)), lift=observed / prevalence))
    return dict(version=1, model=chosen, seed=SEED, horizonDays=HORIZON.days, threshold=threshold,
                splits={name: dict(cutoff=cutoff.date().isoformat(), end=(cutoff+HORIZON).date().isoformat(),
                                   customers=len(parts[name][1]), positives=sum(parts[name][1])) for name, cutoff in CUTOFFS.items()},
                validationAP=validation_ap, prevalence=prevalence,
                rocAUC=float(roc_auc_score(y_test, scores)), averagePrecision=float(average_precision_score(y_test, scores)),
                ruleAP=float(average_precision_score(y_test, rule)),
                precision=float(precision_score(y_test, predicted)), recall=float(recall_score(y_test, predicted)),
                brier=float(brier_score_loss(y_test, scores)), confusion=confusion_matrix(y_test, predicted).tolist(),
                topDecilePrecision=top_precision, topDecileLift=top_precision/prevalence,
                deciles=deciles, thresholdTradeoff=tradeoff)


if __name__ == '__main__':
    report = evaluate(invoice_histories(ROOT / 'data/processed/retail.sqlite'))
    target = ROOT / 'reports/repeat_purchase_model.json'
    target.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f"{report['model']}: test average precision {report['averagePrecision']:.3f}, "
          f"top-decile lift {report['topDecileLift']:.2f}x")
