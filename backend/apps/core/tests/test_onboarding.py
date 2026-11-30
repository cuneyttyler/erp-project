"""Tests for initial tenant onboarding setup and legacy ERP data import."""

from django_tenants.test.cases import TenantTestCase
from rest_framework.test import APIClient

from apps.core.models import Item, Party, User
from apps.plugins.models import PluginState


class OnboardingAndDataImportTests(TenantTestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(username="admin_test", password="secret123")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_setup_updates_packages_and_marks_onboarding_complete(self):
        res = self.client.post(
            "/api/v1/core/onboarding/setup/",
            {"packages": ["inventory", "manufacturing", "purchasing"], "complete": True},
            format="json",
            HTTP_HOST="tenant.test.com",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            set(res.data["tenant"]["active_packages"]),
            {"inventory", "manufacturing", "purchasing"},
        )
        self.assertTrue(res.data["tenant"]["onboarding_completed"])
        self.assertTrue(res.data["tenant"]["is_in_trial"])
        self.assertIsNotNone(res.data["tenant"]["trial_ends_on"])
        self.assertTrue(PluginState.objects.get(key="inventory").is_enabled)
        self.assertFalse(PluginState.objects.get(key="pos").is_enabled)

    def test_import_logo_parties_and_netsis_items(self):
        logo_csv = (
            "CODE,DEFINITION_,TAXNR,TELNRS1,EMAILADDR,CARDTYPE\n"
            "120.01.001,Bull Metal San. A.Ş.,1234567890,05337098954,info@bullmetal.net,customer\n"
            "320.01.002,Ak-Pres A.Ş.,9876543210,02646142200,satis@akpres.com,vendor\n"
        )
        res_parties = self.client.post(
            "/api/v1/core/onboarding/import/",
            {"source": "logo", "data_type": "auto", "raw_text": logo_csv},
            format="json",
            HTTP_HOST="tenant.test.com",
        )
        self.assertEqual(res_parties.status_code, 200)
        self.assertEqual(res_parties.data["data_type"], "parties")
        self.assertEqual(res_parties.data["created"], 2)
        self.assertEqual(Party.objects.count(), 2)
        self.assertEqual(Party.objects.get(name="Ak-Pres A.Ş.").party_type, Party.VENDOR)

        netsis_csv = (
            "STOK_KODU,STOK_ADI,OLCU_BR1\n"
            "SAC-2MM,Paslanmaz Sac 2mm,kg\n"
        )
        res_items = self.client.post(
            "/api/v1/core/onboarding/import/",
            {"source": "netsis", "data_type": "auto", "raw_text": netsis_csv},
            format="json",
            HTTP_HOST="tenant.test.com",
        )
        self.assertEqual(res_items.status_code, 200)
        self.assertEqual(res_items.data["data_type"], "items")
        self.assertEqual(res_items.data["created"], 1)
        self.assertEqual(Item.objects.get(sku="SAC-2MM").unit_of_measure, "kg")
