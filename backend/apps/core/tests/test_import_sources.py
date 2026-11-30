from django.test import SimpleTestCase

from apps.core.import_sources import LOCAL_SOURCES, apply_source_columns
from apps.core.onboarding import SOURCE_SYSTEMS, VALID_SOURCES, _norm_key


class LocalSourceTests(SimpleTestCase):
    def test_all_local_sources_registered(self):
        for s in LOCAL_SOURCES:
            self.assertIn(s["key"], VALID_SOURCES)
        self.assertGreater(len(SOURCE_SYSTEMS), 30)

    def test_party_columns_mapped(self):
        row = {
            _norm_key("Kundennummer"): "K1",
            _norm_key("Firma"): "Acme GmbH",
            _norm_key("USt-IdNr."): "DE1",
            _norm_key("E-Mail"): "a@b.de",
        }
        out = apply_source_columns([row], "lexware")[0]
        self.assertEqual((out["code"], out["name"], out["tax_id"], out["email"]), ("K1", "Acme GmbH", "DE1", "a@b.de"))

    def test_item_columns_mapped(self):
        row = {_norm_key("Artikelcode"): "A1", _norm_key("Omschrijving"): "Staal", _norm_key("Eenheid"): "kg"}
        out = apply_source_columns([row], "exact")[0]
        self.assertEqual((out["sku"], out["name"], out["unit_of_measure"]), ("A1", "Staal", "kg"))

    def test_unknown_source_untouched(self):
        rows = [{"x": "1"}]
        self.assertEqual(apply_source_columns(rows, "logo"), rows)
