# BistScoring — dosya bazlı kod sahipliği takibi

Envanter tarihi: **11 Kasım 2026**. Bu kayıt ilk değerlendirme öncesinde oluşturuldu.

[Kişisel çalışma planı](bistscoring_kod_sahipligi_plani.md)

## Kullanım

- `—`: henüz değerlendirilmedi. Bütün modüller bu durumdan başlar.
- Açıklama: amaç, girdi/çıktı, kullanılan yapılar ve iş kuralları kendi cümlelerinle açıklanır.
- Yazma/değişiklik: gereksinimden bağımsız yeniden kurma veya dosyanın türüne uygun güvenli değişiklik yapılır.
- Test/hata: beklenen davranıştan test çıkarılır; verilen hata bulunur ve düzeltilir.
- Gecikmeli tekrar: en az bir hafta sonra farklı bir örnekle yetkinlik yeniden gösterilir.
- Kanıt: tarih, görev, ilgili test/çalışma ve kullanılan yardım kaydedilir.
- İlk syntax alıştırmaları gerçek modüllerin tamamlandığı anlamına gelmez.
- Paket başlatma, kurulum ve ayar dosyaları için uygun değerlendirme yöntemi kişisel planda açıklanmıştır.
- Yeni MVP dosyaları eklendikçe bu listeye eklenir. Dosya yeniden adlandırılırsa kanıtı korunarak yolu güncellenir.
- Eski/ertelenmiş bir araştırmanın scriptini öğrenmek o araştırmayı yeniden başlatmaz.

## Kapsam özeti

| Grup | Dosya sayısı |
|---|---:|
| Uygulama ve kurulum | 7 |
| Uygulama kaynak kodu | 52 |
| Calistirma ve tani scriptleri | 44 |
| Testler | 42 |
| Veritabani gocleri | 8 |
| Ayarlar ve kaynak politikalari | 24 |

Çıktı arşivleri, özel ortam dosyası, kütüphane iç kodu ve önbellekler bu envantere dahil değildir. Gerekli kaynak/veri belgeleri, ilgili modülün sözleşme ve iş kuralı çalışmasında ele alınır.

## Uygulama ve kurulum

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [main.py](../main.py) | — | — | — | — | — |
| [requirements.txt](../requirements.txt) | — | — | — | — | — |
| [requirements-capital-evidence.txt](../requirements-capital-evidence.txt) | — | — | — | — | — |
| [compose.yaml](../compose.yaml) | — | — | — | — | — |
| [alembic.ini](../alembic.ini) | — | — | — | — | — |
| [.env.example](../.env.example) | — | — | — | — | — |
| [.gitignore](../.gitignore) | — | — | — | — | — |

## Uygulama kaynak kodu

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [src/__init__.py](../src/__init__.py) | — | — | — | — | — |
| [src/database.py](../src/database.py) | — | — | — | — | — |
| [src/datastore_models.py](../src/datastore_models.py) | — | — | — | — | — |
| [src/financial_report_queries.py](../src/financial_report_queries.py) | — | — | — | — | — |
| [src/models.py](../src/models.py) | — | — | — | — | — |
| [src/normalization/__init__.py](../src/normalization/__init__.py) | — | — | — | — | — |
| [src/normalization/financial_items.py](../src/normalization/financial_items.py) | — | — | — | — | — |
| [src/normalization/numbers.py](../src/normalization/numbers.py) | — | — | — | — | — |
| [src/providers/__init__.py](../src/providers/__init__.py) | — | — | — | — | — |
| [src/providers/balance_measurement.py](../src/providers/balance_measurement.py) | — | — | — | — | — |
| [src/providers/borrowing_notes.py](../src/providers/borrowing_notes.py) | — | — | — | — | — |
| [src/providers/capital_timeline.py](../src/providers/capital_timeline.py) | — | — | — | — | — |
| [src/providers/cash_flow_evidence.py](../src/providers/cash_flow_evidence.py) | — | — | — | — | — |
| [src/providers/data.py](../src/providers/data.py) | — | — | — | — | — |
| [src/providers/database_ratios.py](../src/providers/database_ratios.py) | — | — | — | — | — |
| [src/providers/datastore.py](../src/providers/datastore.py) | — | — | — | — | — |
| [src/providers/datastore_identity.py](../src/providers/datastore_identity.py) | — | — | — | — | — |
| [src/providers/equity_comparatives.py](../src/providers/equity_comparatives.py) | — | — | — | — | — |
| [src/providers/equity_table_reviews.py](../src/providers/equity_table_reviews.py) | — | — | — | — | — |
| [src/providers/fx_measurement.py](../src/providers/fx_measurement.py) | — | — | — | — | — |
| [src/providers/kap_capital.py](../src/providers/kap_capital.py) | — | — | — | — | — |
| [src/providers/kap_capital_history.py](../src/providers/kap_capital_history.py) | — | — | — | — | — |
| [src/providers/kap_dataset.py](../src/providers/kap_dataset.py) | — | — | — | — | — |
| [src/providers/market_prices.py](../src/providers/market_prices.py) | — | — | — | — | — |
| [src/providers/materiality.py](../src/providers/materiality.py) | — | — | — | — | — |
| [src/providers/measurement_basis.py](../src/providers/measurement_basis.py) | — | — | — | — | — |
| [src/providers/mkk_capital.py](../src/providers/mkk_capital.py) | — | — | — | — | — |
| [src/providers/peer_universe.py](../src/providers/peer_universe.py) | — | — | — | — | — |
| [src/providers/price_index.py](../src/providers/price_index.py) | — | — | — | — | — |
| [src/providers/share_counts.py](../src/providers/share_counts.py) | — | — | — | — | — |
| [src/providers/supplemental_financials.py](../src/providers/supplemental_financials.py) | — | — | — | — | — |
| [src/providers/ttm_restatement.py](../src/providers/ttm_restatement.py) | — | — | — | — | — |
| [src/ratios/__init__.py](../src/ratios/__init__.py) | — | — | — | — | — |
| [src/ratios/catalog.py](../src/ratios/catalog.py) | — | — | — | — | — |
| [src/ratios/financial_ratios.py](../src/ratios/financial_ratios.py) | — | — | — | — | — |
| [src/ratios/issuer_market.py](../src/ratios/issuer_market.py) | — | — | — | — | — |
| [src/ratios/metrics.py](../src/ratios/metrics.py) | — | — | — | — | — |
| [src/ratios/results.py](../src/ratios/results.py) | — | — | — | — | — |
| [src/sectors/__init__.py](../src/sectors/__init__.py) | — | — | — | — | — |
| [src/sectors/catalog.py](../src/sectors/catalog.py) | — | — | — | — | — |
| [src/services/__init__.py](../src/services/__init__.py) | — | — | — | — | — |
| [src/services/calculate_raw_ratios.py](../src/services/calculate_raw_ratios.py) | — | — | — | — | — |
| [src/services/database_ratios.py](../src/services/database_ratios.py) | — | — | — | — | — |
| [src/services/import_company_sectors.py](../src/services/import_company_sectors.py) | — | — | — | — | — |
| [src/services/import_datastore.py](../src/services/import_datastore.py) | — | — | — | — | — |
| [src/services/import_financial_reports.py](../src/services/import_financial_reports.py) | — | — | — | — | — |
| [src/services/market_data_pipeline.py](../src/services/market_data_pipeline.py) | — | — | — | — | — |
| [src/services/persist_datastore.py](../src/services/persist_datastore.py) | — | — | — | — | — |
| [src/services/point_in_time.py](../src/services/point_in_time.py) | — | — | — | — | — |
| [src/services/research_scoring.py](../src/services/research_scoring.py) | — | — | — | — | — |
| [src/services/score_companies.py](../src/services/score_companies.py) | — | — | — | — | — |
| [src/services/score_sensitivity.py](../src/services/score_sensitivity.py) | — | — | — | — | — |

## Rutin çalıştırma scriptleri

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [scripts/__init__.py](../scripts/__init__.py) | — | — | — | — | — |
| [scripts/audit_dataset_coverage.py](../scripts/audit_dataset_coverage.py) | — | — | — | — | — |
| [scripts/audit_market_data.py](../scripts/audit_market_data.py) | — | — | — | — | — |
| [scripts/build_bist30_kap_dataset.py](../scripts/build_bist30_kap_dataset.py) | — | — | — | — | — |
| [scripts/build_financial_scores.py](../scripts/build_financial_scores.py) | — | — | — | — | — |
| [scripts/build_research_scores.py](../scripts/build_research_scores.py) | — | — | — | — | — |
| [scripts/calculate_database_ratios.py](../scripts/calculate_database_ratios.py) | — | — | — | — | — |
| [scripts/calculate_raw_ratios.py](../scripts/calculate_raw_ratios.py) | — | — | — | — | — |
| [scripts/download_market_data.py](../scripts/download_market_data.py) | — | — | — | — | — |
| [scripts/import_company_sectors.py](../scripts/import_company_sectors.py) | — | — | — | — | — |
| [scripts/import_datastore.py](../scripts/import_datastore.py) | — | — | — | — | — |
| [scripts/import_kap_dataset.py](../scripts/import_kap_dataset.py) | — | — | — | — | — |
| [scripts/validate_growth_ratios.py](../scripts/validate_growth_ratios.py) | — | — | — | — | — |

## Araştırma ve ayrıntılı denetim scriptleri

9 eski araç ortak döviz incelemesi, kaynak planı ve borç denetimi modüllerine
aktarıldı. Eski 9 yönlendirme dosyası kullanıcı onayıyla kaldırıldı.
Güncel uygulama için aşağıdaki üç ortak modülün işlevleri incelenir.

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [scripts/research/__init__.py](../scripts/research/__init__.py) | — | — | — | — | — |
| [scripts/research/fx_tools.py](../scripts/research/fx_tools.py) | — | — | — | — | — |
| [scripts/research/source_plans.py](../scripts/research/source_plans.py) | — | — | — | — | — |
| [scripts/research/borrowing_audits.py](../scripts/research/borrowing_audits.py) | — | — | — | — | — |
| [scripts/research/analyze_score_sensitivity.py](../scripts/research/analyze_score_sensitivity.py) | — | — | — | — | — |
| [scripts/research/archive_capital_support.py](../scripts/research/archive_capital_support.py) | — | — | — | — | — |
| [scripts/research/audit_astor_historical_candidates.py](../scripts/research/audit_astor_historical_candidates.py) | — | — | — | — | — |
| [scripts/research/audit_capital_scope.py](../scripts/research/audit_capital_scope.py) | — | — | — | — | — |
| [scripts/research/audit_comparative_evidence.py](../scripts/research/audit_comparative_evidence.py) | — | — | — | — | — |
| [scripts/research/audit_financial_inputs.py](../scripts/research/audit_financial_inputs.py) | — | — | — | — | — |
| [scripts/research/audit_materiality_impact.py](../scripts/research/audit_materiality_impact.py) | — | — | — | — | — |
| [scripts/research/audit_october_2025_sources.py](../scripts/research/audit_october_2025_sources.py) | — | — | — | — | — |
| [scripts/research/audit_peer_financials.py](../scripts/research/audit_peer_financials.py) | — | — | — | — | — |
| [scripts/research/audit_score_sensitivity.py](../scripts/research/audit_score_sensitivity.py) | — | — | — | — | — |
| [scripts/research/audit_ttm_measurement.py](../scripts/research/audit_ttm_measurement.py) | — | — | — | — | — |
| [scripts/research/audit_ttm_source_completion.py](../scripts/research/audit_ttm_source_completion.py) | — | — | — | — | — |
| [scripts/research/build_capital_timeline.py](../scripts/research/build_capital_timeline.py) | — | — | — | — | — |
| [scripts/research/collect_capital_scope.py](../scripts/research/collect_capital_scope.py) | — | — | — | — | — |
| [scripts/research/collect_financial_notes.py](../scripts/research/collect_financial_notes.py) | — | — | — | — | — |
| [scripts/research/collect_fx_cash_support.py](../scripts/research/collect_fx_cash_support.py) | — | — | — | — | — |
| [scripts/research/collect_kap_capital_evidence.py](../scripts/research/collect_kap_capital_evidence.py) | — | — | — | — | — |
| [scripts/research/collect_peer_financials.py](../scripts/research/collect_peer_financials.py) | — | — | — | — | — |
| [scripts/research/collect_ttm_sources.py](../scripts/research/collect_ttm_sources.py) | — | — | — | — | — |
| [scripts/research/compare_balance_review.py](../scripts/research/compare_balance_review.py) | — | — | — | — | — |
| [scripts/research/reconcile_kap_capital_evidence.py](../scripts/research/reconcile_kap_capital_evidence.py) | — | — | — | — | — |
| [scripts/research/review_capital_discrepancies.py](../scripts/research/review_capital_discrepancies.py) | — | — | — | — | — |
| [scripts/research/review_equity_tables.py](../scripts/research/review_equity_tables.py) | — | — | — | — | — |
| [scripts/research/review_fx_ttm_sources.py](../scripts/research/review_fx_ttm_sources.py) | — | — | — | — | — |
| [scripts/research/review_measurement_bases.py](../scripts/research/review_measurement_bases.py) | — | — | — | — | — |
| [scripts/research/review_peer_sources.py](../scripts/research/review_peer_sources.py) | — | — | — | — | — |
| [scripts/research/review_price_indices.py](../scripts/research/review_price_indices.py) | — | — | — | — | — |

## Testler

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [tests/test_script_layout.py](../tests/test_script_layout.py) | — | — | — | — | — |
| [tests/test_research_tools.py](../tests/test_research_tools.py) | — | — | — | — | — |
| [tests/__init__.py](../tests/__init__.py) | — | — | — | — | — |
| [tests/test_balance_measurement.py](../tests/test_balance_measurement.py) | — | — | — | — | — |
| [tests/test_borrowing_notes.py](../tests/test_borrowing_notes.py) | — | — | — | — | — |
| [tests/test_capital_timeline.py](../tests/test_capital_timeline.py) | — | — | — | — | — |
| [tests/test_cash_flow_evidence.py](../tests/test_cash_flow_evidence.py) | — | — | — | — | — |
| [tests/test_company_scoring.py](../tests/test_company_scoring.py) | — | — | — | — | — |
| [tests/test_comparative_metric_fallbacks.py](../tests/test_comparative_metric_fallbacks.py) | — | — | — | — | — |
| [tests/test_database.py](../tests/test_database.py) | — | — | — | — | — |
| [tests/test_database_ratios.py](../tests/test_database_ratios.py) | — | — | — | — | — |
| [tests/test_datastore_database.py](../tests/test_datastore_database.py) | — | — | — | — | — |
| [tests/test_datastore_identity.py](../tests/test_datastore_identity.py) | — | — | — | — | — |
| [tests/test_datastore_import.py](../tests/test_datastore_import.py) | — | — | — | — | — |
| [tests/test_dated_measurement_policy.py](../tests/test_dated_measurement_policy.py) | — | — | — | — | — |
| [tests/test_equity_table_reviews.py](../tests/test_equity_table_reviews.py) | — | — | — | — | — |
| [tests/test_financial_import.py](../tests/test_financial_import.py) | — | — | — | — | — |
| [tests/test_financial_item_mapping.py](../tests/test_financial_item_mapping.py) | — | — | — | — | — |
| [tests/test_financial_ratios.py](../tests/test_financial_ratios.py) | — | — | — | — | — |
| [tests/test_fx_measurement.py](../tests/test_fx_measurement.py) | — | — | — | — | — |
| [tests/test_issuer_valuation.py](../tests/test_issuer_valuation.py) | — | — | — | — | — |
| [tests/test_kap_capital.py](../tests/test_kap_capital.py) | — | — | — | — | — |
| [tests/test_kap_capital_history.py](../tests/test_kap_capital_history.py) | — | — | — | — | — |
| [tests/test_kap_comparatives.py](../tests/test_kap_comparatives.py) | — | — | — | — | — |
| [tests/test_kap_dataset.py](../tests/test_kap_dataset.py) | — | — | — | — | — |
| [tests/test_market_data_pipeline.py](../tests/test_market_data_pipeline.py) | — | — | — | — | — |
| [tests/test_materiality_policy.py](../tests/test_materiality_policy.py) | — | — | — | — | — |
| [tests/test_mkk_capital.py](../tests/test_mkk_capital.py) | — | — | — | — | — |
| [tests/test_number_normalization.py](../tests/test_number_normalization.py) | — | — | — | — | — |
| [tests/test_peer_identity.py](../tests/test_peer_identity.py) | — | — | — | — | — |
| [tests/test_peer_source_gate.py](../tests/test_peer_source_gate.py) | — | — | — | — | — |
| [tests/test_point_in_time.py](../tests/test_point_in_time.py) | — | — | — | — | — |
| [tests/test_price_index_restatement.py](../tests/test_price_index_restatement.py) | — | — | — | — | — |
| [tests/test_ratio_catalog.py](../tests/test_ratio_catalog.py) | — | — | — | — | — |
| [tests/test_ratio_metric_snapshots.py](../tests/test_ratio_metric_snapshots.py) | — | — | — | — | — |
| [tests/test_raw_ratio_batch.py](../tests/test_raw_ratio_batch.py) | — | — | — | — | — |
| [tests/test_research_scoring.py](../tests/test_research_scoring.py) | — | — | — | — | — |
| [tests/test_reviewed_comparative_sources.py](../tests/test_reviewed_comparative_sources.py) | — | — | — | — | — |
| [tests/test_score_cutoffs.py](../tests/test_score_cutoffs.py) | — | — | — | — | — |
| [tests/test_score_sensitivity.py](../tests/test_score_sensitivity.py) | — | — | — | — | — |
| [tests/test_sector_catalog.py](../tests/test_sector_catalog.py) | — | — | — | — | — |
| [tests/test_ttm_measurement_basis.py](../tests/test_ttm_measurement_basis.py) | — | — | — | — | — |

## Veritabani gocleri

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [migrations/env.py](../migrations/env.py) | — | — | — | — | — |
| [migrations/versions/1964ff128b22_create_companies_table.py](../migrations/versions/1964ff128b22_create_companies_table.py) | — | — | — | — | — |
| [migrations/versions/7b4f2a1c9d80_create_company_sector_history.py](../migrations/versions/7b4f2a1c9d80_create_company_sector_history.py) | — | — | — | — | — |
| [migrations/versions/8c21d7e09a43_add_financial_comparatives.py](../migrations/versions/8c21d7e09a43_add_financial_comparatives.py) | — | — | — | — | — |
| [migrations/versions/8d3c1a7f52b9_create_point_in_time_financial_tables.py](../migrations/versions/8d3c1a7f52b9_create_point_in_time_financial_tables.py) | — | — | — | — | — |
| [migrations/versions/c6a921f83d10_allow_missing_sector_and_store_correction.py](../migrations/versions/c6a921f83d10_allow_missing_sector_and_store_correction.py) | — | — | — | — | — |
| [migrations/versions/d91e34b0c8a2_add_datastore_tables.py](../migrations/versions/d91e34b0c8a2_add_datastore_tables.py) | — | — | — | — | — |
| [migrations/script.py.mako](../migrations/script.py.mako) | — | — | — | — | — |

## Ayarlar ve kaynak politikalari

| Dosya | Açıklama | Yazma/değişiklik | Test/hata | Gecikmeli tekrar | Kanıt |
|---|---|---|---|---|---|
| [config/borrowing_note_reviews.toml](../config/borrowing_note_reviews.toml) | — | — | — | — | — |
| [config/capital_event_reviews.csv](../config/capital_event_reviews.csv) | — | — | — | — | — |
| [config/capital_scope_body_reviews.csv](../config/capital_scope_body_reviews.csv) | — | — | — | — | — |
| [config/capital_timeline_reviews.csv](../config/capital_timeline_reviews.csv) | — | — | — | — | — |
| [config/company_sector_history.csv](../config/company_sector_history.csv) | — | — | — | — | — |
| [config/data_sources.toml](../config/data_sources.toml) | — | — | — | — | — |
| [config/datastore_ticker_history.toml](../config/datastore_ticker_history.toml) | — | — | — | — | — |
| [config/equity_comparative_reviews.toml](../config/equity_comparative_reviews.toml) | — | — | — | — | — |
| [config/equity_table_reviews.json](../config/equity_table_reviews.json) | — | — | — | — | — |
| [config/financial_item_mappings.csv](../config/financial_item_mappings.csv) | — | — | — | — | — |
| [config/financial_note_documents.csv](../config/financial_note_documents.csv) | — | — | — | — | — |
| [config/fx_measurement_reviews.json](../config/fx_measurement_reviews.json) | — | — | — | — | — |
| [config/issuer_valuation_profiles.json](../config/issuer_valuation_profiles.json) | — | — | — | — | — |
| [config/materiality_policy.toml](../config/materiality_policy.toml) | — | — | — | — | — |
| [config/metric_definitions.toml](../config/metric_definitions.toml) | — | — | — | — | — |
| [config/peer_company_reviews.toml](../config/peer_company_reviews.toml) | — | — | — | — | — |
| [config/price_index_reviews.toml](../config/price_index_reviews.toml) | — | — | — | — | — |
| [config/price_validation_evidence.csv](../config/price_validation_evidence.csv) | — | — | — | — | — |
| [config/ratio_definitions.toml](../config/ratio_definitions.toml) | — | — | — | — | — |
| [config/report_measurement_reviews.toml](../config/report_measurement_reviews.toml) | — | — | — | — | — |
| [config/research_balanced_strategy.toml](../config/research_balanced_strategy.toml) | — | — | — | — | — |
| [config/scoring_strategy.toml](../config/scoring_strategy.toml) | — | — | — | — | — |
| [config/sector_ratio_profiles.toml](../config/sector_ratio_profiles.toml) | — | — | — | — | — |
| [config/supplemental_financial_reports.toml](../config/supplemental_financial_reports.toml) | — | — | — | — | — |

## Oturum kaydı

| Tarih | Görev | Bağımsız yapılan | Gereken yardım | Test / karşı örnek | Sonraki tekrar |
|---|---|---|---|---|---|
| Henüz kaydedilmedi | — | — | — | — | — |

## Açık yapı ve karar listesi

| Yapı / iş kuralı | Görüldüğü dosya | Bilinmeyen nokta | Ön koşul | Sonraki görev |
|---|---|---|---|---|
| İlk modül çalışmasında doldurulacak | — | — | — | — |
