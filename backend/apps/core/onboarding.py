"""Initial tenant onboarding (plugin selection) and full-database legacy ERP import."""

import csv
import io
import json
import re
import sqlite3
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlparse

from django.core.exceptions import MultipleObjectsReturned
from django.db import DatabaseError, transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access import audit
from apps.access import permissions as access_permissions
from apps.ai_core import llm_gateway
from apps.hr_payroll.models import Employee
from apps.inventory.models import StockMove, Warehouse
from apps.plugins.models import PluginState
from apps.plugins.registry import PLUGINS
from apps.sales_crm.models import Lead

from .import_sources import apply_source_columns, source_catalog
from .models import Account, Bill, BillLine, Entity, Invoice, InvoiceLine, Item, Party

ALLOWED_PACKAGES = frozenset(p.package for p in PLUGINS if p.package is not None)

SOURCE_SYSTEMS = [
    {
        "key": "logo",
        "label": "Logo (Tiger / GO / Netsis)",
        "sample_csv": (
            "CODE,DEFINITION_,TAXNR,TELNRS1,EMAILADDR,CARDTYPE\n"
            "120.01.001,Atasan Metal San. ve Tic. A.Ş.,1234567890,+90 264 275 11 00,info@atasanmetal.com,customer\n"
            "320.01.002,Ak-Pres Kalıp A.Ş.,9876543210,+90 264 614 22 00,satis@akpres.com,vendor\n"
        ),
    },
    {
        "key": "netsis",
        "label": "Netsis",
        "sample_csv": (
            "STOK_KODU,STOK_ADI,OLCU_BR1\n"
            "SAC-2MM-304,Paslanmaz Sac 2mm 304 Kalite,kg\n"
            "PRFL-40X40,Kutu Profil 40x40x2mm,adet\n"
        ),
    },
    {
        "key": "mikro",
        "label": "Mikro (Run / Jump / Fly)",
        "sample_csv": (
            "cari_kod,cari_unvan1,cari_vdaire_no,cari_cep_tel,cari_EMail\n"
            "C-001,Kar Metal Makine San. A.Ş.,4567890123,+90 264 291 10 00,info@karmetal.com\n"
            "C-002,Modern Ambalaj Sakarya Ltd.,3216549870,+90 264 276 30 00,info@modernambalaj.com\n"
        ),
    },
    {
        "key": "sap_b1",
        "label": "SAP Business One",
        "sample_csv": (
            "CardCode,CardName,LicTradNum,Phone1,E_Mail,CardType\n"
            "C1001,TKG Adapazarı Otomotiv A.Ş.,5554443322,+90 264 275 80 00,info@tkgotomotiv.com,cCustomer\n"
            "S2001,Akcoat Kimyasal Kaplama A.Ş.,1112223344,+90 264 614 90 00,info@akcoat.com,cSupplier\n"
        ),
    },
    {
        "key": "excel_csv",
        "label": "Excel / CSV",
        "sample_csv": (
            "sku,name,unit_of_measure\n"
            "HM-100,DKP Sac Rulo 1.5mm,kg\n"
            "YM-200,Lazer Kesim Şase Gövde,adet\n"
        ),
    },
]

SOURCE_SYSTEMS.extend(source_catalog())

VALID_SOURCES = frozenset(s["key"] for s in SOURCE_SYSTEMS)

_TARGET_FIELDS = {
    "parties": ("name", "party_type", "tax_id", "phone", "email", "code"),
    "items": ("sku", "name", "unit_of_measure"),
    "accounts": ("code", "name", "account_type"),
    "warehouses": ("code", "name"),
    "stock_moves": ("sku", "warehouse_code", "quantity", "move_type", "reference"),
    "invoices": ("party_name", "issue_date", "due_date", "description", "quantity", "unit_price", "currency", "status", "memo"),
    "bills": ("party_name", "issue_date", "due_date", "description", "quantity", "unit_price", "currency", "status", "memo"),
    "employees": ("first_name", "last_name", "national_id", "position", "department", "hire_date", "monthly_gross_salary"),
    "leads": ("name", "party_name", "status", "source", "notes"),
}

_IMPORT_ORDER = {
    "accounts": 1,
    "warehouses": 1,
    "parties": 1,
    "items": 1,
    "employees": 1,
    "stock_moves": 2,
    "leads": 2,
    "invoices": 3,
    "bills": 3,
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DANGEROUS_SQL_RE = re.compile(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b", re.IGNORECASE)
_SAFE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_$.]*$")


def _norm_key(k: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    cleaned = (k or "").translate(tr_map).strip().lower()
    cleaned = re.sub(r"[\s\-./]+", "_", cleaned)
    return cleaned.strip("_")


def _pick(row: dict[str, str], *candidates: str) -> str:
    for c in candidates:
        val = row.get(c)
        if val is not None and str(val).strip():
            return str(val).strip()
    return ""


def _clean_email(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    for part in re.split(r"[;,|\s]+", val):
        part = part.strip()
        if _EMAIL_RE.match(part):
            return part[:254]
    return ""


def _clean_tax_id(raw: str) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", (raw or "").strip())[:11]


def _parse_decimal(raw: str, default: str = "0") -> Decimal:
    val = (raw or "").strip()
    if not val:
        return Decimal(default)
    # Handle Turkish "1.250,50" vs standard "1250.50"
    if "," in val and "." in val:
        if val.rfind(",") > val.rfind("."):
            val = val.replace(".", "").replace(",", ".")
        else:
            val = val.replace(",", "")
    elif "," in val:
        val = val.replace(",", ".")
    val = re.sub(r"[^0-9.\-]", "", val)
    try:
        return Decimal(val) if val else Decimal(default)
    except InvalidOperation:
        return Decimal(default)


def _parse_date(raw: str, fallback: date | None = None) -> date:
    val = (raw or "").strip()
    if val:
        for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(val[:19], fmt).date()
            except ValueError:
                continue
    return fallback or timezone.localdate()


def _parse_rows_from_text(raw_text: str) -> list[dict[str, str]]:
    text = raw_text.strip()
    if not text:
        return []
    if text.startswith("[") or text.startswith("{"):
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            parsed = parsed.get("rows") or parsed.get("data") or parsed.get("items") or [parsed]
        if isinstance(parsed, list):
            return [
                {_norm_key(str(k)): str(v).strip() if v is not None else "" for k, v in item.items()}
                for item in parsed
                if isinstance(item, dict)
            ]

    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []

    sample = "\n".join(lines[:10])
    counts = {sep: sample.count(sep) for sep in (";", "\t", "|", ",")}
    delimiter = max(counts, key=lambda k: counts[k]) if max(counts.values()) > 0 else ","

    if len(lines) > 1 and lines[0].count(delimiter) == 0 and lines[1].count(delimiter) > 0:
        lines = lines[1:]

    reader = csv.DictReader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    rows: list[dict[str, str]] = []
    for raw in reader:
        cleaned = {_norm_key(k): (v or "").strip() for k, v in raw.items() if k is not None}
        if any(cleaned.values()):
            rows.append(cleaned)
    return rows


def _parse_uploaded_file(uploaded_file) -> list[dict[str, str]]:
    name = (uploaded_file.name or "").lower()
    raw_bytes = uploaded_file.read()
    if name.endswith(".xlsx") or name.endswith(".xlsm"):
        try:
            import openpyxl
        except ImportError as exc:
            raise ValueError("XLSX support requires openpyxl; please upload CSV or JSON.") from exc
        try:
            wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        except Exception as exc:
            raise ValueError(f"Could not read Excel workbook: {exc}") from exc
        ws = wb.active
        all_rows = [list(r) for r in ws.iter_rows(values_only=True) if any(v is not None and str(v).strip() for v in r)]
        if not all_rows:
            return []
        if len(all_rows) > 1 and sum(1 for v in all_rows[0] if v is not None) == 1 and sum(1 for v in all_rows[1] if v is not None) > 1:
            all_rows = all_rows[1:]
        headers = [_norm_key(str(h or f"col_{i}")) for i, h in enumerate(all_rows[0])]
        rows = []
        for vals in all_rows[1:]:
            row = {headers[i]: ("" if v is None else str(v).strip()) for i, v in enumerate(vals) if i < len(headers)}
            if any(row.values()):
                rows.append(row)
        return rows

    for enc in ("utf-8-sig", "utf-8", "cp1254", "iso-8859-9", "latin-1"):
        try:
            return _parse_rows_from_text(raw_bytes.decode(enc))
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode uploaded file as UTF-8 or Windows-1254.")


def _connect_external_db(
    *,
    db_url: str = "",
    db_type: str = "postgresql",
    db_host: str = "",
    db_port: str = "",
    db_name: str = "",
    db_user: str = "",
    db_password: str = "",
):
    scheme = (db_type or "postgresql").strip().lower()
    host = db_host.strip()
    port = db_port.strip()
    dbname = db_name.strip()
    user = db_user.strip()
    password = db_password

    if db_url.strip():
        parsed = urlparse(db_url.strip())
        if parsed.scheme:
            scheme = parsed.scheme.split("+")[0].lower()
        if scheme == "sqlite":
            dbname = db_url.strip().replace("sqlite:///", "", 1).replace("sqlite://", "", 1)
        else:
            host = parsed.hostname or host
            port = str(parsed.port) if parsed.port else port
            dbname = parsed.path.lstrip("/") or dbname
            user = parsed.username or user
            password = parsed.password if parsed.password is not None else password

    if scheme in ("postgres", "postgresql"):
        port_num = int(port) if port else 5432
        try:
            import psycopg

            conn = psycopg.connect(
                host=host or "localhost",
                port=port_num,
                dbname=dbname,
                user=user,
                password=password,
                connect_timeout=10,
            )
        except ImportError:
            import psycopg2

            conn = psycopg2.connect(
                host=host or "localhost",
                port=port_num,
                dbname=dbname,
                user=user,
                password=password,
                connect_timeout=10,
            )
        return conn, "postgresql"
    if scheme == "sqlite":
        if not dbname:
            raise ValueError("Provide a SQLite database path.")
        return sqlite3.connect(dbname, timeout=10), "sqlite"
    if scheme == "mysql":
        try:
            import pymysql
        except ImportError as exc:
            raise ValueError("MySQL driver (pymysql) is not installed on the server.") from exc
        conn = pymysql.connect(
            host=host or "localhost",
            port=int(port) if port else 3306,
            database=dbname,
            user=user,
            password=password,
            connect_timeout=10,
        )
        return conn, "mysql"
    if scheme in ("mssql", "sqlserver"):
        try:
            import pyodbc
        except ImportError as exc:
            raise ValueError("SQL Server driver (pyodbc) is not installed on the server.") from exc
        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={host},{port or '1433'};"
            f"DATABASE={dbname};UID={user};PWD={password}"
        )
        return pyodbc.connect(conn_str, timeout=10), "mssql"
    raise ValueError(f"Unsupported database type: {scheme}")


def _list_tables(conn, scheme: str) -> list[tuple[str, str]]:
    cur = conn.cursor()
    if scheme == "postgresql":
        cur.execute(
            "SELECT table_schema, table_name FROM information_schema.tables "
            "WHERE table_schema NOT IN ('pg_catalog', 'information_schema') AND table_type = 'BASE TABLE' "
            "ORDER BY table_schema, table_name"
        )
        tables = []
        for sch, tbl in cur.fetchall():
            tables.append((tbl, f'"{tbl}"') if sch == "public" else (f"{sch}.{tbl}", f'"{sch}"."{tbl}"'))
        return tables
    if scheme == "sqlite":
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
        return [(row[0], f'"{row[0]}"') for row in cur.fetchall()]
    if scheme == "mysql":
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE' ORDER BY table_name"
        )
        return [(row[0], f"`{row[0]}`") for row in cur.fetchall()]
    if scheme == "mssql":
        cur.execute("SELECT TABLE_SCHEMA, TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_SCHEMA, TABLE_NAME")
        return [(f"{r[0]}.{r[1]}", f"[{r[0]}].[{r[1]}]") for r in cur.fetchall()]
    return []


def _fetch_database_tables(
    *,
    db_url: str = "",
    db_type: str = "postgresql",
    db_host: str = "",
    db_port: str = "",
    db_name: str = "",
    db_user: str = "",
    db_password: str = "",
    db_table: str = "",
    db_query: str = "",
    limit: int = 50000,
) -> list[tuple[str, list[dict[str, str]]]]:
    limit = max(1, min(int(limit or 50000), 100000))

    if db_query.strip():
        sql = db_query.strip().rstrip(";")
        if not sql.lower().startswith(("select", "with")):
            raise ValueError("Only read-only SELECT queries are allowed.")
        if _DANGEROUS_SQL_RE.search(sql):
            raise ValueError("Mutating SQL statements are not allowed during import.")
    elif db_table.strip():
        if not _SAFE_IDENT_RE.match(db_table.strip()):
            raise ValueError("Invalid table name.")

    conn = None
    try:
        conn, scheme = _connect_external_db(
            db_url=db_url,
            db_type=db_type,
            db_host=db_host,
            db_port=db_port,
            db_name=db_name,
            db_user=db_user,
            db_password=db_password,
        )
        cur = conn.cursor()

        def _exec_and_read(query_sql: str) -> list[dict[str, str]]:
            cur.execute(query_sql)
            cols = [_norm_key(desc[0]) for desc in (cur.description or [])]
            out: list[dict[str, str]] = []
            while len(out) < limit:
                batch = cur.fetchmany(min(2000, limit - len(out)))
                if not batch:
                    break
                for r in batch:
                    row = {cols[i]: ("" if v is None else str(v).strip()) for i, v in enumerate(r) if i < len(cols)}
                    if any(row.values()):
                        out.append(row)
            return out

        if db_query.strip():
            return [("custom_query", _exec_and_read(db_query.strip().rstrip(";")))]

        if db_table.strip():
            tbl = db_table.strip()
            quoted = f'"{tbl}"' if scheme in ("postgresql", "sqlite") else tbl
            return [(tbl, _exec_and_read(f"SELECT * FROM {quoted} LIMIT {limit}"))]

        tables = _list_tables(conn, scheme)
        if not tables:
            raise ValueError("No tables found in the connected database.")
        results: list[tuple[str, list[dict[str, str]]]] = []
        for display_name, quoted_ident in tables:
            top_clause = f"TOP {limit} " if scheme == "mssql" else ""
            limit_clause = "" if scheme == "mssql" else f" LIMIT {limit}"
            table_rows = _exec_and_read(f"SELECT {top_clause}* FROM {quoted_ident}{limit_clause}")
            if table_rows:
                results.append((display_name, table_rows))
        return results
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Database connection or query failed: {exc}") from exc
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _has_known_columns(rows: list[dict[str, str]], table_hint: str = "") -> bool:
    if not rows:
        return False
    keys = set(rows[0].keys())
    known = {
        "sku", "stok_kodu", "sto_kod", "itemcode", "item_code",
        "name", "definition", "definition_", "cari_isim", "cari_unvan1", "cardname",
        "stok_adi", "sto_isim", "itemname",
        "hesap_kodu", "muhasebe_kodu", "acctcode", "hesap_adi", "acctname",
        "warehouse_code", "depo_kodu", "whscode", "quantity", "miktar", "onhand",
        "issue_date", "fatura_tarihi", "docdate", "hire_date", "ise_giris",
        "first_name", "ad", "lead_name", "firsat_adi",
    }
    return bool(keys & known)


def _infer_llm_mapping(
    rows: list[dict[str, str]],
    requested_data_type: str,
    table_hint: str = "",
) -> dict[str, Any] | None:
    if not rows or not llm_gateway.is_configured():
        return None

    headers = list(rows[0].keys())
    sample_rows = rows[:4]
    system = (
        "You are an ERP data-migration schema mapper. "
        "Given a table name (optional), column headers, and sample rows, "
        "choose the closest target model from: "
        "'parties', 'items', 'accounts', 'warehouses', 'stock_moves', 'invoices', 'bills', 'employees', 'leads', "
        "and map our target fields to exact source column keys.\n"
        "Target schemas:\n"
        "- parties: name, party_type (customer|vendor|both), tax_id, phone, email, code\n"
        "- items: sku, name, unit_of_measure\n"
        "- accounts: code, name, account_type (asset|liability|equity|revenue|expense)\n"
        "- warehouses: code, name\n"
        "- stock_moves: sku, warehouse_code, quantity, move_type (receipt|adjustment), reference\n"
        "- invoices: party_name, issue_date, due_date, description, quantity, unit_price, currency, status, memo\n"
        "- bills: party_name, issue_date, due_date, description, quantity, unit_price, currency, status, memo\n"
        "- employees: first_name, last_name, national_id, position, department, hire_date, monthly_gross_salary\n"
        "- leads: name, party_name, status (new|qualified|won|lost), source, notes\n\n"
        "Return ONLY valid JSON:\n"
        '{"data_type": "<type>", "mapping": {"<target_field>": "<source_column_key>"}, "notes": "<brief>"}'
    )
    user_payload = json.dumps(
        {
            "table_hint": table_hint,
            "requested_data_type": requested_data_type,
            "headers": headers,
            "sample_rows": sample_rows,
        },
        ensure_ascii=False,
    )
    try:
        resp = llm_gateway.create_message(
            system=system,
            messages=[{"role": "user", "content": user_payload}],
            tools=[],
            context="",
        )
        raw_text = "\n".join(resp.text_blocks).strip()
        if not raw_text:
            return None
        fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
        if fence_match:
            raw_text = fence_match.group(1)
        else:
            brace_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
            if brace_match:
                raw_text = brace_match.group(0)
        parsed = json.loads(raw_text)
        dt = str(parsed.get("data_type", "")).strip().lower()
        if dt not in _TARGET_FIELDS:
            return None
        raw_map = parsed.get("mapping") or {}
        if not isinstance(raw_map, dict):
            return None
        allowed = set(_TARGET_FIELDS[dt])
        valid_headers = set(headers)
        clean_map = {
            str(target): str(src)
            for target, src in raw_map.items()
            if str(target) in allowed and str(src) in valid_headers
        }
        if not clean_map:
            return None
        return {
            "data_type": dt,
            "mapping": clean_map,
            "notes": str(parsed.get("notes") or "")[:300],
            "model": llm_gateway.model_name(),
        }
    except Exception:
        return None


def _apply_mapping(rows: list[dict[str, str]], mapping: dict[str, str]) -> list[dict[str, str]]:
    mapped_rows: list[dict[str, str]] = []
    for row in rows:
        new_row = dict(row)
        for target_field, source_col in mapping.items():
            if source_col in row and str(row[source_col]).strip():
                new_row[target_field] = str(row[source_col]).strip()
        mapped_rows.append(new_row)
    return mapped_rows


def _detect_data_type(rows: list[dict[str, str]], requested: str, table_hint: str = "") -> str:
    if requested in _TARGET_FIELDS:
        return requested
    hint = (table_hint or "").lower()
    if any(k in hint for k in ("fatura", "invoice", "oinv", "satis_fat")):
        return "invoices"
    if any(k in hint for k in ("alis_fat", "bill", "opch", "gider_fat")):
        return "bills"
    if any(k in hint for k in ("stok_hareket", "stock_move", "stline", "oitw", "stok_miktar", "stock_level")):
        return "stock_moves"
    if any(k in hint for k in ("depo", "warehouse", "owhs", "ambar")):
        return "warehouses"
    if any(k in hint for k in ("personel", "employee", "calisan", "ohem")):
        return "employees"
    if any(k in hint for k in ("lead", "firsat", "aday", "oopr")):
        return "leads"
    if any(k in hint for k in ("stsab", "stok", "oitm", "item", "product", "urun", "malzeme")):
        return "items"
    if any(k in hint for k in ("clcard", "cari", "ocrd", "customer", "vendor", "party", "musteri")):
        return "parties"
    if any(k in hint for k in ("emuhacc", "hesap_plan", "muhplan", "oact", "account", "muhasebe", "coa")):
        return "accounts"

    if not rows:
        return "parties"
    keys = set(rows[0].keys())
    if keys & {"monthly_gross_salary", "brut_maas", "hire_date", "ise_giris", "national_id", "tckn"}:
        return "employees"
    if keys & {"warehouse_code", "depo_kodu", "whscode"} and keys & {"quantity", "miktar", "onhand"}:
        return "stock_moves"
    if keys & {"warehouse_code", "depo_kodu", "whscode"} and not (keys & {"sku", "stok_kodu"}):
        return "warehouses"
    if keys & {"unit_price", "birim_fiyat", "tutar", "genel_toplam"} and keys & {"issue_date", "fatura_tarihi", "docdate"}:
        return "invoices"
    if keys & {"sku", "stok_kodu", "sto_kod", "itemcode", "item_code", "stok_adi", "sto_isim", "itemname", "unit_of_measure", "olcu_br1"}:
        return "items"
    if keys & {"account_type", "hesap_kodu", "hesap_adi", "muhasebe_kodu", "acctcode", "acctname"}:
        return "accounts"
    return "parties"


def _map_party_type(raw_type: str) -> str:
    t = (raw_type or "").strip().lower()
    if t == "s" or any(k in t for k in ("vendor", "supplier", "satıcı", "satici", "tedarik", "csupplier", "320")):
        return Party.VENDOR
    if any(k in t for k in ("both", "her ikisi", "ikisi")):
        return Party.BOTH
    return Party.CUSTOMER


def _map_account_type(raw_type: str, code: str) -> str:
    t = (raw_type or "").strip().lower()
    if t in (Account.ASSET, Account.LIABILITY, Account.EQUITY, Account.REVENUE, Account.EXPENSE):
        return t
    if any(k in t for k in ("varlık", "varlik", "aktif", "dönen", "duran")):
        return Account.ASSET
    if any(k in t for k in ("borç", "borc", "pasif", "yükümlülük")):
        return Account.LIABILITY
    if any(k in t for k in ("özkaynak", "ozkaynak", "sermaye")):
        return Account.EQUITY
    if any(k in t for k in ("gelir", "satış", "satis", "hasılat")):
        return Account.REVENUE
    if any(k in t for k in ("gider", "maliyet", "masraf")):
        return Account.EXPENSE
    if code.startswith(("1", "2")):
        return Account.ASSET
    if code.startswith(("3", "4")):
        return Account.LIABILITY
    if code.startswith("5"):
        return Account.EQUITY
    if code.startswith("6"):
        return Account.REVENUE
    return Account.EXPENSE


def _get_or_create_default_entity(tenant) -> Entity:
    entity = Entity.objects.filter(is_active=True).order_by("id").first()
    if entity:
        return entity
    return Entity.objects.create(
        name=(tenant.name if tenant else "Ana Şirket"),
        code="HQ",
        currency="TRY",
        is_active=True,
    )


def _get_or_create_party_by_name(entity: Entity, name: str, default_type: str) -> Party:
    clean_name = name[:255]
    existing = Party.objects.filter(entity=entity, name=clean_name).first()
    if existing:
        return existing
    return Party.objects.create(entity=entity, name=clean_name, party_type=default_type, is_active=True)


def run_import(
    *,
    rows: list[dict[str, str]],
    source: str,
    data_type: str,
    tenant: Any,
    dry_run: bool = False,
    use_llm: str = "auto",
    table_hint: str = "",
) -> dict[str, Any]:
    rows = apply_source_columns(rows, source)
    llm_info: dict[str, Any] | None = None
    should_try_llm = use_llm == "true" or (
        use_llm == "auto" and (source == "excel_csv" or not _has_known_columns(rows, table_hint=table_hint))
    )
    if should_try_llm:
        llm_info = _infer_llm_mapping(rows, data_type, table_hint=table_hint)
        if llm_info:
            rows = _apply_mapping(rows, llm_info["mapping"])
            if data_type == "auto":
                data_type = llm_info["data_type"]

    resolved_type = _detect_data_type(rows, data_type, table_hint=table_hint)
    entity = _get_or_create_default_entity(tenant)

    created = 0
    updated = 0
    skipped = 0
    errors: list[str] = []
    warnings: list[str] = []
    preview: list[dict[str, str]] = []

    for idx, row in enumerate(rows, start=1):
        try:
            with transaction.atomic():
                if resolved_type == "items":
                    sku = _pick(row, "sku", "stok_kodu", "sto_kod", "itemcode", "item_code", "code", "kod")
                    name = _pick(row, "name", "stok_adi", "sto_isim", "itemname", "item_name", "ad", "urun_adi")
                    uom = _pick(row, "unit_of_measure", "unit", "birim", "olcu_br1", "sto_birim1_ad", "invntryuom") or "adet"
                    if not sku or not name:
                        skipped += 1
                        if len(errors) < 20:
                            errors.append(f"Row {idx}: missing required sku or name.")
                        continue
                    if len(preview) < 5:
                        preview.append({"sku": sku[:50], "name": name[:255], "unit_of_measure": uom[:20]})
                    if not dry_run:
                        _, is_new = Item.objects.update_or_create(
                            sku=sku[:50],
                            defaults={"name": name[:255], "unit_of_measure": uom[:20], "is_active": True},
                        )
                        created += 1 if is_new else 0
                        updated += 0 if is_new else 1
                    else:
                        created += 1

                elif resolved_type == "accounts":
                    code = _pick(row, "code", "kod", "hesap_kodu", "muhasebe_kodu", "acctcode", "acct_code")
                    name = _pick(row, "name", "definition", "definition_", "ad", "hesap_adi", "acctname", "acct_name")
                    raw_type = _pick(row, "account_type", "type", "tip", "hesap_turu")
                    if not code or not name:
                        skipped += 1
                        if len(errors) < 20:
                            errors.append(f"Row {idx}: missing required code or name.")
                        continue
                    acc_type = _map_account_type(raw_type, code)
                    if len(preview) < 5:
                        preview.append({"code": code[:20], "name": name[:255], "account_type": acc_type})
                    if not dry_run:
                        try:
                            _, is_new = Account.objects.update_or_create(
                                entity=entity,
                                code=code[:20],
                                defaults={"name": name[:255], "account_type": acc_type, "is_active": True},
                            )
                        except MultipleObjectsReturned:
                            acc = Account.objects.filter(entity=entity, code=code[:20]).first()
                            acc.name = name[:255]
                            acc.account_type = acc_type
                            acc.is_active = True
                            acc.save()
                            is_new = False
                        created += 1 if is_new else 0
                        updated += 0 if is_new else 1
                    else:
                        created += 1

                elif resolved_type == "warehouses":
                    code = _pick(row, "code", "warehouse_code", "depo_kodu", "whscode", "kod")
                    name = _pick(row, "name", "warehouse_name", "depo_adi", "whsname", "ad")
                    if not code or not name:
                        skipped += 1
                        continue
                    if len(preview) < 5:
                        preview.append({"code": code[:20], "name": name[:255]})
                    if not dry_run:
                        _, is_new = Warehouse.objects.update_or_create(
                            code=code[:20],
                            defaults={"name": name[:255], "is_active": True},
                        )
                        created += 1 if is_new else 0
                        updated += 0 if is_new else 1
                    else:
                        created += 1

                elif resolved_type == "stock_moves":
                    sku = _pick(row, "sku", "stok_kodu", "itemcode", "item_code")
                    wh_code = _pick(row, "warehouse_code", "depo_kodu", "whscode") or "MAIN"
                    qty = _parse_decimal(_pick(row, "quantity", "miktar", "onhand", "stok_miktari"), "0")
                    move_type = _pick(row, "move_type", "hareket_tipi") or StockMove.RECEIPT
                    if move_type not in (StockMove.RECEIPT, StockMove.TRANSFER_IN, StockMove.TRANSFER_OUT, StockMove.ADJUSTMENT, StockMove.PICK):
                        move_type = StockMove.RECEIPT
                    ref = _pick(row, "reference", "referans", "belge_no") or f"IMPORT-{idx}"
                    if not sku:
                        skipped += 1
                        continue
                    if len(preview) < 5:
                        preview.append({"sku": sku[:50], "warehouse_code": wh_code[:20], "quantity": str(qty)})
                    if not dry_run:
                        item_obj, _ = Item.objects.get_or_create(
                            sku=sku[:50],
                            defaults={"name": _pick(row, "item_name", "name", "stok_adi") or sku[:50], "unit_of_measure": "adet"},
                        )
                        wh_obj, _ = Warehouse.objects.get_or_create(
                            code=wh_code[:20],
                            defaults={"name": f"Depo {wh_code[:20]}"},
                        )
                        StockMove.objects.create(
                            item=item_obj,
                            warehouse=wh_obj,
                            move_type=move_type,
                            quantity=qty,
                            reference=ref[:255],
                        )
                    created += 1

                elif resolved_type in ("invoices", "bills"):
                    is_inv = resolved_type == "invoices"
                    party_name = _pick(row, "party_name", "customer_name", "vendor_name", "cari_unvan", "cari_adi", "cardname", "firma", "name")
                    if not party_name:
                        skipped += 1
                        continue
                    issue_dt = _parse_date(_pick(row, "issue_date", "fatura_tarihi", "docdate", "tarih"))
                    due_dt = _parse_date(_pick(row, "due_date", "vade_tarihi", "docduedate"), fallback=issue_dt + timedelta(days=30))
                    desc = _pick(row, "description", "aciklama", "kalem", "item_name") or ("Satış Kalemi" if is_inv else "Alış Kalemi")
                    qty = _parse_decimal(_pick(row, "quantity", "miktar"), "1")
                    unit_price = _parse_decimal(_pick(row, "unit_price", "birim_fiyat", "tutar", "doctotal"), "0")
                    currency = (_pick(row, "currency", "doviz", "para_birimi") or "TRY")[:3].upper()
                    doc_status = (_pick(row, "status", "durum") or "sent").lower()
                    if doc_status not in ("draft", "sent", "partially_paid", "paid", "cancelled"):
                        doc_status = "sent"
                    memo = _pick(row, "memo", "notlar", "belge_no", "docnum")[:255]
                    if len(preview) < 5:
                        preview.append({"party": party_name[:60], "issue_date": issue_dt.isoformat(), "amount": str(qty * unit_price), "status": doc_status})
                    if not dry_run:
                        party_obj = _get_or_create_party_by_name(entity, party_name, Party.CUSTOMER if is_inv else Party.VENDOR)
                        if is_inv:
                            doc = Invoice.objects.create(party=party_obj, issue_date=issue_dt, due_date=due_dt, currency=currency, status=doc_status, memo=memo)
                            InvoiceLine.objects.create(invoice=doc, description=desc[:255], quantity=qty, unit_price=unit_price)
                        else:
                            doc = Bill.objects.create(party=party_obj, issue_date=issue_dt, due_date=due_dt, currency=currency, status=doc_status, memo=memo)
                            BillLine.objects.create(bill=doc, description=desc[:255], quantity=qty, unit_price=unit_price)
                    created += 1

                elif resolved_type == "employees":
                    first_name = _pick(row, "first_name", "ad", "isim")
                    last_name = _pick(row, "last_name", "soyad", "soyisim")
                    if not first_name and _pick(row, "name", "ad_soyad", "full_name"):
                        parts = _pick(row, "name", "ad_soyad", "full_name").split()
                        first_name = parts[0]
                        last_name = " ".join(parts[1:]) or "-"
                    if not first_name:
                        skipped += 1
                        continue
                    nat_id = _clean_tax_id(_pick(row, "national_id", "tckn", "tc_kimlik"))
                    pos = _pick(row, "position", "pozisyon", "unvan", "gorev")[:100]
                    dept = _pick(row, "department", "departman", "bolum")[:100]
                    hire_dt = _parse_date(_pick(row, "hire_date", "ise_giris", "baslama_tarihi"))
                    salary = _parse_decimal(_pick(row, "monthly_gross_salary", "brut_maas", "maas", "salary"), "25000")
                    if len(preview) < 5:
                        preview.append({"first_name": first_name[:100], "last_name": last_name[:100], "department": dept, "salary": str(salary)})
                    if not dry_run:
                        _, is_new = Employee.objects.update_or_create(
                            first_name=first_name[:100],
                            last_name=(last_name or "-")[:100],
                            defaults={"national_id": nat_id, "position": pos, "department": dept, "hire_date": hire_dt, "monthly_gross_salary": salary, "is_active": True},
                        )
                        created += 1 if is_new else 0
                        updated += 0 if is_new else 1
                    else:
                        created += 1

                elif resolved_type == "leads":
                    name = _pick(row, "name", "lead_name", "firsat_adi", "konu", "ad")
                    if not name:
                        skipped += 1
                        continue
                    party_name = _pick(row, "party_name", "firma", "company")
                    lead_status = (_pick(row, "status", "durum") or Lead.NEW).lower()
                    if lead_status not in (Lead.NEW, Lead.QUALIFIED, Lead.WON, Lead.LOST):
                        lead_status = Lead.NEW
                    lead_src = _pick(row, "source", "kaynak")[:100]
                    notes = _pick(row, "notes", "notlar", "aciklama")
                    if len(preview) < 5:
                        preview.append({"name": name[:100], "status": lead_status, "source": lead_src})
                    if not dry_run:
                        party_obj = _get_or_create_party_by_name(entity, party_name, Party.CUSTOMER) if party_name else None
                        _, is_new = Lead.objects.update_or_create(
                            name=name[:255],
                            defaults={"party": party_obj, "status": lead_status, "source": lead_src, "notes": notes},
                        )
                        created += 1 if is_new else 0
                        updated += 0 if is_new else 1
                    else:
                        created += 1

                else:  # parties
                    name = _pick(
                        row,
                        "name", "definition", "definition_", "cari_isim", "cari_unvan1", "cardname",
                        "card_name", "unvan", "ad", "company_name", "firma",
                    )
                    tax_id = _clean_tax_id(
                        _pick(row, "tax_id", "taxnr", "vergi_numarasi", "cari_vdaire_no", "lictradnum", "vkn", "tckn")
                    )
                    phone = _pick(row, "phone", "telnrs1", "telefon", "cari_cep_tel", "phone1", "tel")[:30]
                    raw_email = _pick(row, "email", "emailaddr", "eposta", "cari_email", "e_mail", "mail")
                    email = _clean_email(raw_email)
                    if raw_email and not email and len(warnings) < 10:
                        warnings.append(f"Row {idx}: invalid email '{raw_email[:40]}' cleared.")
                    raw_type = _pick(row, "party_type", "cardtype", "card_type", "type", "tip", "cari_tip")
                    code_hint = _pick(row, "code", "cari_kod", "cardcode", "card_code", "cari_kodu")
                    if not raw_type and code_hint.startswith("320"):
                        raw_type = "vendor"
                    if not name:
                        skipped += 1
                        if len(errors) < 20:
                            errors.append(f"Row {idx}: missing required name.")
                        continue
                    party_type = _map_party_type(raw_type)
                    if len(preview) < 5:
                        preview.append({
                            "name": name[:255],
                            "party_type": party_type,
                            "tax_id": tax_id,
                            "phone": phone,
                            "email": email,
                        })
                    if not dry_run:
                        try:
                            _, is_new = Party.objects.update_or_create(
                                entity=entity,
                                name=name[:255],
                                defaults={
                                    "party_type": party_type,
                                    "tax_id": tax_id,
                                    "phone": phone,
                                    "email": email,
                                    "is_active": True,
                                },
                            )
                        except MultipleObjectsReturned:
                            party = Party.objects.filter(entity=entity, name=name[:255]).first()
                            party.party_type = party_type
                            party.tax_id = tax_id
                            party.phone = phone
                            party.email = email
                            party.is_active = True
                            party.save()
                            is_new = False
                        created += 1 if is_new else 0
                        updated += 0 if is_new else 1
                    else:
                        created += 1
        except Exception as exc:
            skipped += 1
            if len(errors) < 20:
                errors.append(f"Row {idx}: {exc}")

    return {
        "source": source,
        "data_type": resolved_type,
        "dry_run": dry_run,
        "total_rows": len(rows),
        "created": created,
        "updated": updated,
        "skipped": skipped,
        "errors": errors,
        "warnings": warnings,
        "preview": preview,
        "llm_mapping": llm_info,
    }


class OnboardingSetupView(APIView):
    """Saves selected packages/plugins and optionally marks tenant onboarding complete."""

    def post(self, request):
        if not access_permissions.is_org_admin(request.user):
            return Response(
                {"detail": "Only an organization administrator can complete initial setup."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return Response({"detail": "No tenant context."}, status=status.HTTP_400_BAD_REQUEST)

        packages = request.data.get("packages")
        complete = bool(request.data.get("complete", False))

        if packages is not None:
            if not isinstance(packages, list):
                return Response({"detail": "'packages' must be a list."}, status=status.HTTP_400_BAD_REQUEST)
            allowed = ALLOWED_PACKAGES
            if not getattr(tenant, "is_in_trial", False):
                from .billing import allowed_packages_for_tier

                allowed = allowed_packages_for_tier(getattr(tenant, "subscription_tier", "starter"))
            cleaned_packages = sorted({str(p) for p in packages if str(p) in allowed})
            max_addons = 3 + int(getattr(tenant, "extra_plugin_slots", 0) or 0)
            if not getattr(tenant, "is_in_trial", False) and len(cleaned_packages) > max_addons:
                return Response(
                    {"detail": f"Your plan allows up to {max_addons} add-on plugins. Purchase additional plugin slots in Settings > Subscription."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            tenant.active_packages = cleaned_packages

            for plugin in PLUGINS:
                if plugin.package is None:
                    continue
                enabled = plugin.package in cleaned_packages
                PluginState.objects.update_or_create(
                    key=plugin.key,
                    defaults={"is_enabled": enabled, "updated_by": request.user},
                )

        if complete:
            tenant.onboarding_completed = True
        if tenant.trial_ends_on is None:
            tenant.trial_ends_on = timezone.localdate() + timedelta(days=30)

        tenant.save()

        audit.record(
            user=request.user,
            channel=audit.channel_of(request),
            action="onboarding.setup",
            target_type="tenant",
            target_id=tenant.schema_name,
            target_label=tenant.name,
            after={
                "active_packages": tenant.active_packages,
                "onboarding_completed": tenant.onboarding_completed,
            },
        )

        from .views import _serialize_user_with_tenant

        return Response(_serialize_user_with_tenant(request, request.user))


class DataImportView(APIView):
    """Imports full ERP master & operational data from Logo, Netsis, Mikro, SAP B1, Excel/CSV, or external DB."""

    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        return Response({"sources": SOURCE_SYSTEMS})

    def post(self, request):
        if not access_permissions.is_org_admin(request.user):
            return Response(
                {"detail": "Only an organization administrator can import data."},
                status=status.HTTP_403_FORBIDDEN,
            )

        source = str(request.data.get("source", "excel_csv")).strip().lower()
        if source not in VALID_SOURCES:
            source = "excel_csv"
        data_type = str(request.data.get("data_type", "auto")).strip().lower()
        dry_run = str(request.data.get("dry_run", "false")).lower() in ("true", "1", "yes")
        use_llm = str(request.data.get("use_llm", "auto")).strip().lower()
        if use_llm not in ("auto", "true", "false"):
            use_llm = "auto"

        uploaded_file = request.FILES.get("file")
        raw_text = request.data.get("raw_text", "")
        db_url = str(request.data.get("db_url", "") or "").strip()
        db_host = str(request.data.get("db_host", "") or "").strip()
        db_name = str(request.data.get("db_name", "") or "").strip()
        db_table = str(request.data.get("db_table", "") or "").strip()
        db_query = str(request.data.get("db_query", "") or "").strip()

        is_db_mode = bool(db_url or db_host or db_name or db_table or db_query)
        tables_data: list[tuple[str, list[dict[str, str]]]] = []

        try:
            if uploaded_file is not None:
                rows = _parse_uploaded_file(uploaded_file)
                tables_data = [("file", rows)] if rows else []
            elif is_db_mode:
                tables_data = _fetch_database_tables(
                    db_url=db_url,
                    db_type=str(request.data.get("db_type", "postgresql") or "postgresql"),
                    db_host=db_host,
                    db_port=str(request.data.get("db_port", "") or ""),
                    db_name=db_name,
                    db_user=str(request.data.get("db_user", "") or ""),
                    db_password=str(request.data.get("db_password", "") or ""),
                    db_table=db_table,
                    db_query=db_query,
                    limit=int(request.data.get("db_limit", 50000) or 50000),
                )
            elif isinstance(raw_text, str) and raw_text.strip():
                rows = _parse_rows_from_text(raw_text)
                tables_data = [("raw_text", rows)] if rows else []
            else:
                return Response(
                    {"detail": "Provide an uploaded CSV/XLSX/JSON file, pasted 'raw_text', or database connection details."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            return Response({"detail": f"Failed to parse input data: {exc}"}, status=status.HTTP_400_BAD_REQUEST)

        if not tables_data:
            return Response({"detail": "No data rows found in the provided input."}, status=status.HTTP_400_BAD_REQUEST)

        # Sort tables so master data (parties, items, accounts, warehouses, employees) imports before dependent tables.
        ordered_tables = sorted(
            tables_data,
            key=lambda pair: _IMPORT_ORDER.get(_detect_data_type(pair[1], data_type, table_hint=pair[0]), 2),
        )

        try:
            if len(ordered_tables) == 1 and not is_db_mode:
                result = run_import(
                    rows=ordered_tables[0][1],
                    source=source,
                    data_type=data_type,
                    tenant=getattr(request, "tenant", None),
                    dry_run=dry_run,
                    use_llm=use_llm,
                )
            else:
                tables_imported = []
                total_rows = 0
                total_created = 0
                total_updated = 0
                total_skipped = 0
                all_errors: list[str] = []
                all_warnings: list[str] = []
                preview: list[dict[str, str]] = []
                last_llm = None
                resolved_types = set()

                for tbl_name, tbl_rows in ordered_tables:
                    sub = run_import(
                        rows=tbl_rows,
                        source=source,
                        data_type=data_type,
                        tenant=getattr(request, "tenant", None),
                        dry_run=dry_run,
                        use_llm=use_llm,
                        table_hint=tbl_name,
                    )
                    total_rows += sub["total_rows"]
                    total_created += sub["created"]
                    total_updated += sub["updated"]
                    total_skipped += sub["skipped"]
                    resolved_types.add(sub["data_type"])
                    if sub.get("llm_mapping"):
                        last_llm = sub["llm_mapping"]
                    for err in sub.get("errors", []):
                        if len(all_errors) < 20:
                            all_errors.append(f"[{tbl_name}] {err}")
                    for warn in sub.get("warnings", []):
                        if len(all_warnings) < 10:
                            all_warnings.append(f"[{tbl_name}] {warn}")
                    if len(preview) < 5:
                        preview.extend(sub.get("preview", [])[: 5 - len(preview)])
                    tables_imported.append(
                        {
                            "table": tbl_name,
                            "data_type": sub["data_type"],
                            "total_rows": sub["total_rows"],
                            "created": sub["created"],
                            "updated": sub["updated"],
                            "skipped": sub["skipped"],
                            "llm_mapping": sub.get("llm_mapping"),
                        }
                    )

                result = {
                    "source": source,
                    "data_type": ", ".join(sorted(resolved_types)) if len(resolved_types) > 1 else next(iter(resolved_types)),
                    "dry_run": dry_run,
                    "total_rows": total_rows,
                    "created": total_created,
                    "updated": total_updated,
                    "skipped": total_skipped,
                    "errors": all_errors,
                    "warnings": all_warnings,
                    "preview": preview,
                    "llm_mapping": last_llm,
                    "tables_imported": tables_imported,
                }
        except DatabaseError as exc:
            return Response(
                {
                    "detail": "Database schema mismatch or database error during import. Run tenant migrations or check schema.",
                    "schema_error": str(exc),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not dry_run:
            audit.record(
                user=request.user,
                channel=audit.channel_of(request),
                action="onboarding.data_import",
                target_type="import",
                target_id=str(result["data_type"])[:64],
                target_label=f"{source}:{result['data_type']}"[:64],
                after={
                    "created": result["created"],
                    "updated": result["updated"],
                    "skipped": result["skipped"],
                },
            )

        return Response(result, status=status.HTTP_200_OK)
