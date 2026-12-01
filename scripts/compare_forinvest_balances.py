"""Isolated ForInvest balance staging and KAP comparison; never imports into SQL."""
import argparse
from pathlib import Path
import json
import sys

from src.cli import run_main
from src.services.forinvest_balances import compare_forinvest_balances,review_forinvest_collection


def main(argv=None):
    tokens=list(sys.argv[1:] if argv is None else argv)
    if tokens and tokens[0]=='versions':
        from src.services.forinvest_balances import DEFAULT_VERSION_REVIEWS, review_balance_versions
        from src.run_settings import load_run_settings
        parser=argparse.ArgumentParser(description='İncelenmiş bilanço sürümlerini ve aylık bilinirlik seçimlerini ayrı tut')
        parser.add_argument('--reviews',type=Path,default=DEFAULT_VERSION_REVIEWS)
        parser.add_argument('--output',type=Path,required=True)
        parser.add_argument('--run-settings',type=Path)
        args=parser.parse_args(tokens[1:])
        result=review_balance_versions(output=args.output,reviews_path=args.reviews,
            run_settings=load_run_settings(args.run_settings) if args.run_settings else None)
        print(json.dumps(result,ensure_ascii=False))
        return result
    if tokens and tokens[0]=='collection':
        parser=argparse.ArgumentParser(description='ForInvest ham arşivini çevrimdışı CSV ve kapsam raporuna dönüştür')
        parser.add_argument('collection_root',type=Path)
        parser.add_argument('--output',type=Path,required=True)
        parser.add_argument('--kap-reference-root',type=Path,help='İsteğe bağlı mevcut KAP emsal arşivi; indirme yapılmaz')
        args=parser.parse_args(tokens[1:])
        result=review_forinvest_collection(collection_root=args.collection_root,output=args.output,
                                           kap_reference_root=args.kap_reference_root)
        print(json.dumps({k:result[k] for k in ('status','company_count','source_count','daily_price_rows',
            'financial_statement_snapshots','rejected_sources','issue_counts','kap_comparison_counts')},ensure_ascii=False))
        return result
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--response', required=True, type=Path,
                        help='Archived request/response/received_at JSON; no live request is made')
    parser.add_argument('--period', required=True, help='Exact YYYY-3/6/9/12 reporting period')
    parser.add_argument('--companies', required=True, nargs='+', help='Explicit company codes')
    parser.add_argument('--kap-dataset', type=Path,
                        default=Path('data/BIST30_KAP_2025-10-23_asof_2026-10-23'))
    parser.add_argument('--output', required=True, type=Path, help='New isolated directory; never overwritten')
    args = parser.parse_args(tokens)
    result = compare_forinvest_balances(response_path=args.response, kap_root=args.kap_dataset,
                                       companies=args.companies, term=args.period, output=args.output)
    print(json.dumps({k: result[k] for k in ['status', 'mapped_items', 'item_status_counts', 'ratio_results']},
                     ensure_ascii=True, default=str))
    if result['status'] == 'REVIEW_REQUIRED':
        raise SystemExit(2)


if __name__ == '__main__':
    run_main(main)
