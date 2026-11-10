"""Descriptive threshold sweep for observed runtime deviations; not a predictive evaluation."""
import argparse
import csv
import json
from pathlib import Path

LABELS = {'E1': 0, 'E2': 0, 'E3': 1, 'E4': 0, 'E5': 0}


def analyze(rows, thresholds=None):
    if thresholds is None:
        thresholds = [round(i / 10, 1) for i in range(1, 9)]
    by_scenario = {r['scenario']: r for r in rows}
    if len(by_scenario) != len(rows) or set(by_scenario) != set(LABELS):
        raise ValueError('Expected exactly one row per scenario E1-E5')
    scores = {}
    for scenario, row in by_scenario.items():
        if row.get('runtime_effect_status') != 'MEASURED_DEVIATION':
            raise ValueError(f'{scenario}: runtime effect is not measured')
        score = float(row['runtime_impact_score'])
        if not 0 <= score <= 1:
            raise ValueError(f'{scenario}: score outside [0,1]')
        scores[scenario] = score
    summary, predictions = [], []
    for threshold in thresholds:
        tp = fp = tn = fn = 0
        for scenario in sorted(LABELS):
            predicted = int(scores[scenario] >= threshold)
            actual = LABELS[scenario]
            tp += predicted == 1 and actual == 1
            fp += predicted == 1 and actual == 0
            tn += predicted == 0 and actual == 0
            fn += predicted == 0 and actual == 1
            predictions.append({'threshold': threshold, 'scenario': scenario,
                                'observed_control_change_label': actual,
                                'runtime_impact_score': scores[scenario],
                                'threshold_flag': predicted})
        summary.append({'threshold': threshold, 'tp': int(tp), 'fp': int(fp),
                        'tn': int(tn), 'fn': int(fn),
                        'precision': round(tp / (tp + fp), 4) if tp + fp else '',
                        'recall': round(tp / (tp + fn), 4) if tp + fn else '',
                        'f1': round(2 * tp / (2 * tp + fp + fn), 4) if 2 * tp + fp + fn else ''})
    return summary, predictions


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.input.open(newline='', encoding='utf-8-sig') as handle:
        rows = list(csv.DictReader(handle))
    summary, predictions = analyze(rows)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / 'threshold_sensitivity.csv', summary)
    write_csv(args.output / 'threshold_predictions.csv', predictions)
    (args.output / 'limitations.json').write_text(json.dumps({
        'labels': LABELS,
        'label_source': 'scenario design / previously reported observed control changes, NOT independent blinded ground truth',
        'score_source': 'scenario-level reported aggregate speed p95, NOT per-run raw ROS logs',
        'decision_rule': 'runtime_impact_score >= threshold',
        'interpretation': 'descriptive in-sample threshold sweep, NOT generalization or attack detection performance',
        'boundary': 'score 0.7 is flagged at threshold 0.7, not at 0.8'
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'scenarios': len(rows), 'thresholds': len(summary), 'output': str(args.output)}))


if __name__ == '__main__':
    main()
