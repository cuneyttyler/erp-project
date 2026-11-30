"""Local (European) accounting/ERP export layouts for the data-import feature.

Each entry maps the column headers that package typically exports (customers /
suppliers, stock items, chart of accounts) onto the importer's target fields.
`apply_source_columns` adds the target fields to every row, so the regular
import logic in `onboarding.run_import` handles the rest.

Headers are best-effort: real exports vary by version and by the user's
template, so unmapped columns are left in place and the import still falls
back to the generic aliases (and the LLM mapper for unknown layouts).
"""

from __future__ import annotations

import re

_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _norm(k: str) -> str:
    cleaned = (k or "").translate(_TR).strip().lower()
    return re.sub(r"[\s\-./]+", "_", cleaned).strip("_")


def _as_tuple(v) -> tuple[str, ...]:
    if not v:
        return ()
    return (v,) if isinstance(v, str) else tuple(v)


# Sample data shown by "load sample" (kept generic and in EUR-region style).
_SAMPLE_PARTIES = [
    ("C-1001", "Northern Metal Works Ltd.", "DE123456789", "+49 30 1234567", "info@northernmetal.example"),
    ("C-1002", "Atlas Packaging GmbH", "DE987654321", "+49 40 7654321", "sales@atlaspack.example"),
]


def _src(key, label, countries, *, code, name, tax, phone, email, sku, iname, unit, acode=None, aname=None):
    cols = {
        "code": _as_tuple(code),
        "name": _as_tuple(name),
        "tax_id": _as_tuple(tax),
        "phone": _as_tuple(phone),
        "email": _as_tuple(email),
        "sku": _as_tuple(sku),
        "item_name": _as_tuple(iname),
        "unit_of_measure": _as_tuple(unit),
        "acct_code": _as_tuple(acode) or _as_tuple(code),
        "acct_name": _as_tuple(aname) or _as_tuple(name),
    }
    return {"key": key, "label": label, "countries": countries, "columns": cols}


LOCAL_SOURCES = [
    # --- DACH ---
    _src("datev", "DATEV", ["DE", "AT"], code="Konto", name=["Name (Adressatentyp Unternehmen)", "Kontobeschriftung"],
         tax="EU-USt-IdNr.", phone="Telefon", email="E-Mail", sku="Artikelnummer", iname="Bezeichnung", unit="Einheit"),
    _src("lexware", "Lexware / lexoffice", ["DE"], code="Kundennummer", name="Firma", tax="USt-IdNr.", phone="Telefon",
         email="E-Mail", sku="Artikelnummer", iname="Bezeichnung", unit="Einheit"),
    _src("sevdesk", "sevDesk", ["DE"], code="Kundennummer", name="Organisation", tax="USt-IdNr.", phone="Telefon",
         email="E-Mail", sku="Artikelnummer", iname="Name", unit="Einheit"),
    _src("bmd", "BMD NTCS", ["AT"], code="Kontonummer", name="Bezeichnung", tax="UID", phone="Telefon", email="E-Mail",
         sku="Artikelnummer", iname="Artikelbezeichnung", unit="Einheit"),
    _src("abacus", "Abacus", ["CH"], code="Adressnummer", name="Name", tax="MWST-Nr", phone="Telefon", email="E-Mail",
         sku="Artikelnummer", iname="Bezeichnung", unit="Einheit"),
    # --- France / Benelux ---
    _src("sage_fr", "Sage / Ciel / EBP", ["FR"], code=["Numéro de compte", "Code client"], name=["Intitulé", "Raison sociale"],
         tax="N° TVA", phone="Téléphone", email="E-mail", sku="Référence", iname="Désignation", unit="Unité"),
    _src("exact", "Exact Online / Globe", ["NL", "BE"], code="Debiteurnummer", name="Naam", tax="BTW-nummer",
         phone="Telefoon", email="E-mail", sku="Artikelcode", iname="Omschrijving", unit="Eenheid"),
    _src("twinfield", "Twinfield / Yuki / Informer", ["NL", "BE"], code="Code", name="Naam", tax="BTW nummer",
         phone="Telefoon", email="E-mail", sku="Artikelcode", iname="Omschrijving", unit="Eenheid"),
    _src("winbooks", "WinBooks / Octopus", ["BE", "LU"], code="Code", name="Nom", tax="N° TVA", phone="Téléphone",
         email="E-mail", sku="Référence", iname="Désignation", unit="Unité"),
    # --- UK / Ireland ---
    _src("sage_uk", "Sage 50 / Sage 200", ["GB", "IE"], code=["A/C Ref", "Nominal Code"], name=["Name", "Company Name"],
         tax="VAT Reg Number", phone="Telephone", email="E-mail", sku="Stock Code", iname="Description", unit="Unit Of Sale"),
    _src("xero", "Xero / QuickBooks / FreeAgent", ["GB", "IE"], code=["AccountNumber", "*Code"], name=["*ContactName", "ContactName", "*Name"],
         tax="TaxNumber", phone="PhoneNumber", email="EmailAddress", sku=["*ItemCode", "ItemCode"], iname="ItemName",
         unit="Unit"),
    # --- Southern Europe ---
    _src("sage_es", "Sage / A3 / ContaPlus", ["ES"], code=["Código", "Cuenta"], name=["Razón social", "Título"], tax="NIF",
         phone="Teléfono", email="Email", sku="Artículo", iname="Descripción", unit="Unidad"),
    _src("teamsystem", "TeamSystem / Zucchetti / Passepartout", ["IT", "SM", "VA"], code="Codice", name="Ragione sociale",
         tax="Partita IVA", phone="Telefono", email="Email", sku="Articolo", iname="Descrizione", unit="Unità di misura"),
    _src("primavera", "Primavera / PHC / Sage", ["PT"], code="Cliente", name="Nome", tax="Número Contribuinte",
         phone="Telefone", email="Email", sku="Artigo", iname="Descrição", unit="Unidade"),
    _src("softone", "SoftOne / Epsilon Net", ["GR", "CY"], code="Κωδικός", name="Επωνυμία", tax="ΑΦΜ",
         phone="Τηλέφωνο", email="Email", sku="Κωδικός είδους", iname="Περιγραφή", unit="ΜΜ"),
    _src("pantheon", "Pantheon / Synesis", ["RS", "HR", "BA", "ME", "MK", "SI", "XK"], code="Šifra", name="Naziv",
         tax="PIB", phone="Telefon", email="E-mail", sku="Šifra artikla", iname="Naziv artikla", unit="JM"),
    _src("minimax", "Minimax / Pantheon SI", ["SI"], code="Šifra", name="Naziv", tax="ID za DDV", phone="Telefon",
         email="E-pošta", sku="Šifra artikla", iname="Naziv artikla", unit="EM"),
    # --- Nordics ---
    _src("visma", "Visma / Fortnox", ["SE"], code="Kundnummer", name="Namn", tax="Organisationsnummer", phone="Telefon",
         email="E-post", sku="Artikelnummer", iname="Beskrivning", unit="Enhet"),
    _src("visma_no", "Visma / Tripletex / PowerOffice", ["NO"], code="Kundenr", name="Navn", tax="Organisasjonsnummer",
         phone="Telefon", email="E-post", sku="Varenr", iname="Beskrivelse", unit="Enhet"),
    _src("economic", "e-conomic / Dinero", ["DK"], code="Kundenr.", name="Navn", tax="CVR-nr.", phone="Telefon",
         email="E-mail", sku="Varenr.", iname="Varenavn", unit="Enhed"),
    _src("procountor", "Procountor / Netvisor", ["FI"], code="Asiakasnumero", name="Nimi", tax="Y-tunnus", phone="Puhelin",
         email="Sähköposti", sku="Tuotekoodi", iname="Tuotenimi", unit="Yksikkö"),
    _src("is_dk", "DK Hugbúnaður / Navision IS", ["IS"], code="Reikningsnúmer", name="Nafn", tax="Kennitala",
         phone="Sími", email="Netfang", sku="Vörunúmer", iname="Lýsing", unit="Eining"),
    # --- Central & Eastern Europe ---
    _src("subiekt", "InsERT Subiekt / Symfonia / Comarch", ["PL"], code=["Symbol", "Kod kontrahenta"], name="Nazwa", tax="NIP",
         phone="Telefon", email="E-mail", sku="Symbol towaru", iname="Nazwa towaru", unit="Jednostka miary"),
    _src("pohoda", "Pohoda / Money S3 / ABRA", ["CZ", "SK"], code="Kód", name="Firma", tax="DIČ", phone="Telefon",
         email="Email", sku="Kód zásoby", iname="Název", unit="MJ"),
    _src("kulcs_soft", "Kulcs-Soft / RLB / ProfiTrend", ["HU"], code="Partnerkód", name="Név", tax="Adószám",
         phone="Telefon", email="E-mail", sku="Cikkszám", iname="Megnevezés", unit="Mennyiségi egység"),
    _src("saga", "SAGA / WinMentor / Nexus", ["RO", "MD"], code="Cod", name="Denumire", tax="Cod fiscal", phone="Telefon",
         email="Email", sku="Cod articol", iname="Denumire articol", unit="UM"),
    _src("microinvest", "Microinvest / Business Navigator", ["BG"], code="Код", name="Име", tax="ЕИК", phone="Телефон",
         email="Имейл", sku="Код на артикул", iname="Артикул", unit="Мярка"),
    _src("onec", "1C:Enterprise / BAS", ["UA", "BY"], code="Код", name="Наименование", tax="ИНН", phone="Телефон",
         email="Электронная почта", sku="Артикул", iname="Наименование товара", unit="Единица измерения"),
    # --- Baltics ---
    _src("merit", "Merit Aktiva / Directo", ["EE"], code="Kood", name="Nimi", tax="KMKR nr", phone="Telefon",
         email="E-post", sku="Artikli kood", iname="Artikli nimi", unit="Ühik"),
    _src("jumis", "Tildes Jumis / Zeta / Standard Books", ["LV"], code="Kods", name="Nosaukums", tax="PVN reģ. Nr.",
         phone="Tālrunis", email="E-pasts", sku="Preces kods", iname="Preces nosaukums", unit="Mērvienība"),
    _src("rivile", "Rivile / Centas / Finvalda", ["LT"], code="Kodas", name="Pavadinimas", tax="PVM kodas",
         phone="Telefonas", email="El. paštas", sku="Prekės kodas", iname="Prekės pavadinimas", unit="Matavimo vnt."),
]

_BY_KEY = {s["key"]: s for s in LOCAL_SOURCES}

# target field -> list of normalised source headers
_MAPS: dict[str, dict[str, set[str]]] = {}
for _s in LOCAL_SOURCES:
    _MAPS[_s["key"]] = {
        field: {_norm(h) for h in headers} for field, headers in _s["columns"].items() if headers
    }


def _sample_csv(src: dict) -> str:
    c = src["columns"]

    def first(field: str, default: str) -> str:
        return c[field][0] if c[field] else default

    header = [first("code", "code"), first("name", "name"), first("tax_id", "tax_id"),
              first("phone", "phone"), first("email", "email")]
    lines = [",".join(header)]
    for row in _SAMPLE_PARTIES:
        lines.append(",".join(row))
    return "\n".join(lines) + "\n"


def source_catalog() -> list[dict]:
    """Entries appended to SOURCE_SYSTEMS (key/label/sample_csv/countries)."""
    return [
        {"key": s["key"], "label": s["label"], "countries": s["countries"], "sample_csv": _sample_csv(s)}
        for s in LOCAL_SOURCES
    ]


def apply_source_columns(rows: list[dict[str, str]], source: str) -> list[dict[str, str]]:
    """Fill generic target fields from the source package's own column names."""
    maps = _MAPS.get(source)
    if not maps or not rows:
        return rows
    out: list[dict[str, str]] = []
    for row in rows:
        new = dict(row)

        def grab(field: str) -> str:
            for k, v in row.items():
                if k in maps.get(field, ()) and str(v).strip():
                    return str(v).strip()
            return ""

        # Items vs parties/accounts share "name"; item-specific headers win when present.
        sku = grab("sku")
        item_name = grab("item_name")
        if sku and "sku" not in new:
            new["sku"] = sku
        if item_name and sku:
            new.setdefault("name", item_name)
        for field in ("name", "tax_id", "phone", "email", "unit_of_measure"):
            val = grab(field)
            if val and not str(new.get(field, "")).strip():
                new[field] = val
        code = grab("code")
        if code and not str(new.get("code", "")).strip():
            new["code"] = code
        out.append(new)
    return out
