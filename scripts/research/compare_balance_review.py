"""Compare the protected baseline with the separately generated balance review run."""
import csv
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BEFORE = ROOT / 'outputs/financial_scores_before_balance_review_2026-11-05'
AFTER = ROOT / 'outputs/financial_scores_balance_review_2026-11-05'


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, default=BEFORE)
    parser.add_argument('--after', type=Path, default=AFTER)
    parser.add_argument('--as-of', help='Compare one monthly date, YYYY-MM-DD')
    args = parser.parse_args()
    before_folder, after_folder = args.before, args.after
    changes = []
    counts = {}
    for filename, keys, fields in (
        ('company_scores.csv', ('company_code', 'as_of'), ('status', 'score', 'rank', 'selected')),
        ('ratio_score_components.csv', ('company_code', 'as_of', 'ratio_code'), ('status', 'raw_value')),
    ):
        before = {tuple(r[k] for k in keys): r for r in read(before_folder / filename)
                  if args.as_of is None or r['as_of'][:10]==args.as_of}
        after = {tuple(r[k] for k in keys): r for r in read(after_folder / filename)
                 if args.as_of is None or r['as_of'][:10]==args.as_of}
        if not before or not after:
            raise ValueError('No rows for the requested comparison date')
        if before.keys() != after.keys():
            raise ValueError('Comparison keys differ')
        counts[filename] = len(before)
        for key, old in before.items():
            new = after[key]
            for field in fields:
                if old[field] != new[field]:
                    changes.append(dict(file=filename, key='|'.join(key), field=field,
                                        before=old[field], after=new[field]))
    with (after_folder / 'changes.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['file', 'key', 'field', 'before', 'after'])
        writer.writeheader()
        writer.writerows(changes)
    old_summary = json.loads((before_folder / 'summary.json').read_text(encoding='utf-8'))
    new_summary = json.loads((after_folder / 'summary.json').read_text(encoding='utf-8'))
    if args.as_of:
        for summary in (old_summary,new_summary):
            summary['months']=[m for m in summary['months'] if m['as_of'][:10]==args.as_of]
        old_summary['decision_counts']=dict(Counter(r['status'] for r in read(before_folder/'company_scores.csv')
                                                    if r['as_of'][:10]==args.as_of))
        new_summary['decision_counts']=dict(Counter(r['status'] for r in read(after_folder/'company_scores.csv')
                                                    if r['as_of'][:10]==args.as_of))
    result = dict(compared_rows=counts, changes=dict(Counter(r['file'] + ':' + r['field'] for r in changes)),
        before_decisions=old_summary['decision_counts'], after_decisions=new_summary['decision_counts'],
        changed_selection_months=[n['as_of'] for o, n in zip(old_summary['months'], new_summary['months'])
                                 if o['selected'] != n['selected']],
        hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (before_folder.resolve()/'company_scores.csv', after_folder.resolve()/'company_scores.csv',
                          ROOT/'config/financial_item_mappings.csv', ROOT/'config/metric_definitions.toml',
                          ROOT/'src/providers/balance_measurement.py', ROOT/'src/ratios/metrics.py')})
    (after_folder / 'comparison.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
