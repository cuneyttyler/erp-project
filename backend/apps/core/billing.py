"""Paddle Billing subscription & payment integration for ERPIntel tenants."""

import hashlib
import hmac
import json
import os
import uuid
from datetime import timedelta
from typing import Any

import requests
from django.conf import settings
from django.utils import timezone
from django_tenants.utils import schema_context
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access import audit
from apps.access import permissions as access_permissions
from apps.plugins.models import PluginState
from apps.plugins.registry import PLUGINS
from apps.tenants.models import Client

PLAN_CATALOG: dict[str, dict[str, Any]] = {
    "starter": {
        "key": "starter",
        "name_tr": "Starter: Mikro Atölye",
        "name_en": "Starter: Micro Workshop",
        "monthly_price_try": 10000,
        "packages": ["general_ledger", "arap", "item_catalog", "inventory"],
    },
    "growth": {
        "key": "growth",
        "name_tr": "Kategori 1: KOBİ / Atölye",
        "name_en": "Category 1: SME / Workshop",
        "monthly_price_try": 12000,
        "packages": ["general_ledger", "arap", "item_catalog", "inventory", "purchasing", "manufacturing"],
    },
    "professional": {
        "key": "professional",
        "name_tr": "Kategori 2: OSB Orta Ölçekli",
        "name_en": "Category 2: OSB Mid-Size",
        "monthly_price_try": 16000,
        "packages": [
            "general_ledger",
            "arap",
            "item_catalog",
            "inventory",
            "purchasing",
            "manufacturing",
            "sales_crm",
            "hr_payroll",
            "bi",
        ],
    },
    "enterprise": {
        "key": "enterprise",
        "name_tr": "Kategori 3: Kurumsal",
        "name_en": "Category 3: Enterprise",
        "monthly_price_try": 20000,
        "packages": sorted({p.package for p in PLUGINS if p.package is not None}),
    },
}

MAX_USERS_BY_TIER: dict[str, int | None] = {
    "starter": 5,
    "growth": 15,
    "professional": 40,
    "enterprise": None,
}

MAX_ENTITIES_BY_TIER: dict[str, int | None] = {
    "starter": 1,
    "growth": 1,
    "professional": 3,
    "enterprise": None,
}


def allowed_packages_for_tier(tier: str | None) -> frozenset[str]:
    plan = PLAN_CATALOG.get((tier or "starter").lower(), PLAN_CATALOG["starter"])
    return frozenset(plan["packages"])


def _paddle_config() -> tuple[str, str, str, str]:
    api_key = (getattr(settings, "PADDLE_API_KEY", "") or os.environ.get("PADDLE_API_KEY", "")).strip()
    webhook_secret = (getattr(settings, "PADDLE_WEBHOOK_SECRET", "") or os.environ.get("PADDLE_WEBHOOK_SECRET", "")).strip()
    base_url = (
        getattr(settings, "PADDLE_BASE_URL", "")
        or os.environ.get("PADDLE_BASE_URL", "https://api.paddle.com")
    ).strip().rstrip("/")
    client_token = (getattr(settings, "PADDLE_CLIENT_TOKEN", "") or os.environ.get("PADDLE_CLIENT_TOKEN", "")).strip()
    return api_key, webhook_secret, base_url, client_token


def is_paddle_configured() -> bool:
    api_key, _, _, _ = _paddle_config()
    return bool(api_key)


def _paddle_request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    api_key, _, base_url, _ = _paddle_config()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    resp = requests.request(method, f"{base_url}{path}", json=payload, headers=headers, timeout=20)
    resp.raise_for_status()
    return resp.json()


def _verify_paddle_signature(raw_body: bytes, sig_header: str, secret: str) -> bool:
    """Verifies Paddle-Signature: ts=<timestamp>;h1=<hex_hmac_sha256>."""
    if not secret or not sig_header:
        return False
    parts = {}
    for item in sig_header.split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip()] = v.strip()
    ts = parts.get("ts")
    h1 = parts.get("h1")
    if not ts or not h1:
        return False
    signed_payload = f"{ts}:".encode("utf-8") + raw_body
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, h1)


def _compute_price(plan_key: str, cycle: str) -> int:
    monthly = PLAN_CATALOG[plan_key]["monthly_price_try"]
    if cycle == "annual":
        return int(round(monthly * 12 * 0.8))
    return int(monthly)


def _sync_tenant_packages(tenant: Client, plan_key: str, user=None) -> None:
    pkgs = PLAN_CATALOG[plan_key]["packages"]
    tenant.subscription_tier = plan_key
    tenant.active_packages = pkgs
    for plugin in PLUGINS:
        if plugin.package is None:
            continue
        PluginState.objects.update_or_create(
            key=plugin.key,
            defaults={"is_enabled": plugin.package in pkgs, "updated_by": user},
        )


def _serialize_billing(tenant: Client) -> dict[str, Any]:
    _, _, base_url, client_token = _paddle_config()
    return {
        "plan": tenant.subscription_tier,
        "billing_status": tenant.billing_status,
        "trial_ends_on": tenant.trial_ends_on.isoformat() if tenant.trial_ends_on else None,
        "billing_period_end": tenant.billing_period_end.isoformat() if tenant.billing_period_end else None,
        "is_in_trial": bool(tenant.is_in_trial),
        "provider": "paddle",
        "paddle_configured": is_paddle_configured(),
        "paddle_client_token": client_token,
        "paddle_environment": "sandbox" if "sandbox" in base_url else "production",
        "subscription_ref": tenant.iyzico_subscription_ref,
        "plans": list(PLAN_CATALOG.values()),
        "included_addons": 3,
        "extra_plugin_slots": int(getattr(tenant, "extra_plugin_slots", 0) or 0),
        "max_addons": 3 + int(getattr(tenant, "extra_plugin_slots", 0) or 0),
        "addon_price_try": 2000,
        "addon_price_eur": 50,
        "history": list(reversed(tenant.billing_history or []))[:20],
    }


class BillingStatusView(APIView):
    def get(self, request):
        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return Response({"detail": "No tenant context."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_serialize_billing(tenant))


class BillingSubscribeView(APIView):
    """Creates a Paddle Checkout transaction (or sandbox simulation when PADDLE_API_KEY is unset)."""

    def post(self, request):
        if not access_permissions.is_org_admin(request.user):
            return Response(
                {"detail": "Only an organization administrator can manage billing."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return Response({"detail": "No tenant context."}, status=status.HTTP_400_BAD_REQUEST)

        plan_key = str(request.data.get("plan") or "starter").strip().lower()
        if plan_key not in PLAN_CATALOG:
            return Response({"detail": "Invalid subscription plan."}, status=status.HTTP_400_BAD_REQUEST)

        cycle = str(request.data.get("billing_cycle") or "monthly").strip().lower()
        if cycle not in ("monthly", "annual"):
            cycle = "monthly"

        amount = _compute_price(plan_key, cycle)
        origin = (request.META.get("HTTP_ORIGIN") or request.build_absolute_uri("/").rstrip("/")).rstrip("/")

        if is_paddle_configured():
            env_price_id = os.environ.get(f"PADDLE_PRICE_{plan_key.upper()}_{cycle.upper()}", "").strip()
            if env_price_id:
                items = [{"price_id": env_price_id, "quantity": 1}]
            else:
                plan_name = PLAN_CATALOG[plan_key]["name_en"]
                items = [
                    {
                        "quantity": 1,
                        "price": {
                            "description": f"ERPIntel {plan_name} ({cycle})",
                            "name": f"{plan_name} - {cycle.title()}",
                            "unit_price": {"amount": str(amount * 100), "currency_code": "TRY"},
                            "billing_cycle": {
                                "interval": "year" if cycle == "annual" else "month",
                                "frequency": 1,
                            },
                            "product": {
                                "name": f"ERPIntel {plan_name}",
                                "tax_category": "saas",
                            },
                        },
                    }
                ]

            payload: dict[str, Any] = {
                "items": items,
                "custom_data": {
                    "tenant_schema": tenant.schema_name,
                    "plan": plan_key,
                    "billing_cycle": cycle,
                    "user_id": str(request.user.id),
                },
                "checkout": {"url": f"{origin}/settings?tab=billing&paddle_status=success"},
            }
            if tenant.iyzico_customer_ref:
                payload["customer_id"] = tenant.iyzico_customer_ref

            try:
                res = _paddle_request("POST", "/transactions", payload)
            except requests.HTTPError as exc:
                err_body = exc.response.text if exc.response is not None else str(exc)
                return Response({"detail": f"Paddle error: {err_body[:300]}"}, status=status.HTTP_502_BAD_GATEWAY)
            except Exception as exc:
                return Response({"detail": f"Paddle connection error: {exc}"}, status=status.HTTP_502_BAD_GATEWAY)

            tx = res.get("data") or {}
            checkout_url = (tx.get("checkout") or {}).get("url")
            if not checkout_url:
                return Response({"detail": "Paddle did not return a checkout URL."}, status=status.HTTP_502_BAD_GATEWAY)

            return Response(
                {
                    "mode": "paddle_checkout",
                    "checkout_url": checkout_url,
                    "transaction_id": tx.get("id"),
                }
            )

        # Sandbox simulation when PADDLE_API_KEY is not configured
        today = timezone.localdate()
        period_days = 365 if cycle == "annual" else 30
        ref_id = f"pdl-sim-{tenant.schema_name}-{uuid.uuid4().hex[:8]}"

        _sync_tenant_packages(tenant, plan_key, request.user)
        with schema_context("public"):
            tenant.billing_status = "active"
            tenant.billing_period_end = today + timedelta(days=period_days)
            tenant.iyzico_subscription_ref = ref_id
            history = list(tenant.billing_history or [])
            history.append(
                {
                    "id": ref_id,
                    "date": today.isoformat(),
                    "plan": plan_key,
                    "billing_cycle": cycle,
                    "amount": amount,
                    "currency": "TRY",
                    "provider": "paddle",
                    "mode": "paddle_sandbox_sim",
                    "status": "paid",
                }
            )
            tenant.billing_history = history
            tenant.save()

        audit.record(
            user=request.user,
            channel=audit.channel_of(request),
            action="billing.paddle_subscribe",
            target_type="tenant",
            target_id=tenant.schema_name,
            target_label=f"{plan_key}:{cycle}",
            after={"plan": plan_key, "amount": amount, "currency": "TRY", "reference": ref_id},
        )

        from .views import _serialize_user_with_tenant

        return Response(
            {
                "mode": "paddle_sandbox_sim",
                "billing": _serialize_billing(tenant),
                "user": _serialize_user_with_tenant(request, request.user),
            }
        )


class BillingCancelView(APIView):
    def post(self, request):
        if not access_permissions.is_org_admin(request.user):
            return Response(
                {"detail": "Only an organization administrator can cancel billing."},
                status=status.HTTP_403_FORBIDDEN,
            )

        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return Response({"detail": "No tenant context."}, status=status.HTTP_400_BAD_REQUEST)

        sub_ref = (tenant.iyzico_subscription_ref or "").strip()
        if is_paddle_configured() and sub_ref.startswith("sub_"):
            try:
                _paddle_request("POST", f"/subscriptions/{sub_ref}/cancel", {"effective_from": "immediately"})
            except Exception as exc:
                return Response({"detail": f"Paddle cancellation failed: {exc}"}, status=status.HTTP_502_BAD_GATEWAY)

        with schema_context("public"):
            tenant.billing_status = "cancelled"
            tenant.save(update_fields=["billing_status"])

        audit.record(
            user=request.user,
            channel=audit.channel_of(request),
            action="billing.paddle_cancel",
            target_type="tenant",
            target_id=tenant.schema_name,
            target_label=tenant.subscription_tier,
            after={"billing_status": "cancelled"},
        )

        return Response(_serialize_billing(tenant))


class PaddleWebhookView(APIView):
    """Receives Paddle Billing webhooks (transaction.completed, subscription.*) and updates tenant state."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        _, webhook_secret, _, _ = _paddle_config()
        sig_header = request.headers.get("Paddle-Signature", "")
        if webhook_secret and not _verify_paddle_signature(request.body, sig_header, webhook_secret):
            return Response({"detail": "Invalid Paddle signature."}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            event = json.loads(request.body.decode("utf-8"))
        except Exception:
            return Response({"detail": "Invalid JSON payload."}, status=status.HTTP_400_BAD_REQUEST)

        event_type = str(event.get("event_type") or "")
        data = event.get("data") or {}
        custom = data.get("custom_data") or {}
        schema_name = str(custom.get("tenant_schema") or "").strip()
        plan_key = str(custom.get("plan") or "starter").strip().lower()
        cycle = str(custom.get("billing_cycle") or "monthly").strip().lower()

        if not schema_name:
            return Response({"received": True, "ignored": "no_tenant_schema"})

        tenant = Client.objects.filter(schema_name=schema_name).first()
        if tenant is None:
            return Response({"received": True, "ignored": "tenant_not_found"})

        if event_type in ("transaction.completed", "subscription.activated", "subscription.updated"):
            if plan_key not in PLAN_CATALOG:
                plan_key = tenant.subscription_tier or "starter"
            today = timezone.localdate()
            period_days = 365 if cycle == "annual" else 30
            sub_id = str(data.get("subscription_id") or data.get("id") or "")
            cust_id = str(data.get("customer_id") or "")

            with schema_context(tenant.schema_name):
                _sync_tenant_packages(tenant, plan_key, None)

            with schema_context("public"):
                tenant.billing_status = "active"
                tenant.billing_period_end = today + timedelta(days=period_days)
                if sub_id:
                    tenant.iyzico_subscription_ref = sub_id
                if cust_id:
                    tenant.iyzico_customer_ref = cust_id
                if event_type == "transaction.completed":
                    history = list(tenant.billing_history or [])
                    tx_id = str(data.get("id") or sub_id)
                    if not any(h.get("id") == tx_id for h in history):
                        history.append(
                            {
                                "id": tx_id,
                                "date": today.isoformat(),
                                "plan": plan_key,
                                "billing_cycle": cycle,
                                "amount": _compute_price(plan_key, cycle),
                                "currency": "TRY",
                                "provider": "paddle",
                                "mode": "paddle_webhook",
                                "status": "paid",
                            }
                        )
                        tenant.billing_history = history
                tenant.save()

        elif event_type == "subscription.canceled":
            with schema_context("public"):
                tenant.billing_status = "cancelled"
                tenant.save(update_fields=["billing_status"])

        elif event_type == "subscription.past_due":
            with schema_context("public"):
                tenant.billing_status = "past_due"
                tenant.save(update_fields=["billing_status"])

        return Response({"received": True, "event_type": event_type})


class AddonCheckoutView(APIView):
    """Purchase N additional add-on plugin slots (€50 / 2.000 TL each per month)."""

    def post(self, request):
        if not access_permissions.is_org_admin(request.user):
            return Response({"detail": "Only an organization administrator can purchase add-ons."}, status=status.HTTP_403_FORBIDDEN)
        tenant = getattr(request, "tenant", None)
        if tenant is None:
            return Response({"detail": "No tenant context."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            quantity = int(request.data.get("quantity", 1))
        except (TypeError, ValueError):
            quantity = 0
        if quantity < 1 or quantity > 8:
            return Response({"detail": "Quantity must be between 1 and 8."}, status=status.HTTP_400_BAD_REQUEST)

        price_id = os.environ.get("PADDLE_PRICE_ADDON_PLUGIN", "").strip()
        if is_paddle_configured() and price_id:
            resp = _paddle_request(
                "POST",
                "/transactions",
                {
                    "items": [{"price_id": price_id, "quantity": quantity}],
                    "custom_data": {"tenant_schema": tenant.schema_name, "addon_quantity": quantity},
                },
            )
            data = resp.get("data") or {}
            checkout_url = (data.get("checkout") or {}).get("url")
            return Response({
                "mode": "paddle",
                "transaction_id": data.get("id", ""),
                "checkout_url": checkout_url,
                "quantity": quantity,
            })

        with schema_context("public"):
            tenant.extra_plugin_slots = int(getattr(tenant, "extra_plugin_slots", 0) or 0) + quantity
            history = list(tenant.billing_history or [])
            history.append({
                "date": timezone.now().isoformat(),
                "plan": f"+{quantity} Add-on Plugin(s)",
                "cycle": "monthly",
                "amount": quantity * 2000,
                "status": "paid",
                "provider": "paddle_demo",
            })
            tenant.billing_history = history
            tenant.save(update_fields=["extra_plugin_slots", "billing_history"])

        return Response({
            "mode": "demo",
            "quantity": quantity,
            "extra_plugin_slots": tenant.extra_plugin_slots,
            "max_addons": 3 + tenant.extra_plugin_slots,
        })
