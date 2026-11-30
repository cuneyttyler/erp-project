# Data Import Test Users & Credentials

Each import source option has a dedicated test tenant and organization-admin user for testing Settings -> Data Import.

| Source Option | Tenant Schema | Username | Password | Company Name | Sample Dataset |
|---|---|---|---|---|---|
| Logo (Tiger / GO / Netsis) | `test_logo` | `test_logo` | `LogoTest!2026` | Test Logo A.Ş. | `docs/sample_import_data/logo_parties_60.csv` |
| Netsis | `test_netsis` | `test_netsis` | `NetsisTest!2026` | Test Netsis A.Ş. | `docs/sample_import_data/netsis_items_60.csv` |
| Mikro (Run / Jump / Fly) | `test_mikro` | `test_mikro` | `MikroTest!2026` | Test Mikro A.Ş. | `docs/sample_import_data/mikro_parties_60.csv` |
| SAP Business One | `test_sap_b1` | `test_sap_b1` | `SapB1Test!2026` | Test SAP B1 A.Ş. | `docs/sample_import_data/sap_b1_parties_60.csv` |
| Excel / CSV (Custom + LLM) | `test_excel_csv` | `test_excel_csv` | `ExcelTest!2026` | Test Excel/CSV A.Ş. | `docs/sample_import_data/custom_crm_export_60.xlsx` & `custom_products_60.csv` |

## How to Sign In

1. Open `/login` (`http://localhost:5173/login`).
2. Enter the **Username** and **Password** from the table above (single-URL multi-tenancy automatically resolves the tenant from the user's credentials).
3. Go to **Settings -> Data Import** (`/settings?tab=import`).
