from django.db import connection
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

from .models import Client

TENANT_COOKIE_NAME = "erp_tenant"


class SingleUrlTenantMiddleware(MiddlewareMixin):
    """
    Allows all customers to access the app from a single URL (e.g. erpintel.com
    or localhost:5173) instead of requiring per-customer subdomains.

    Runs right after TenantMainMiddleware (which sets the default host tenant)
    and before SessionMiddleware: if an `erp_tenant` cookie (set at login) is
    present, it switches the active Postgres schema to that tenant so session
    and auth middleware read from the right tenant schema.
    """

    def process_request(self, request):
        schema = request.COOKIES.get(TENANT_COOKIE_NAME) or request.headers.get("X-Tenant-Schema")
        if not schema or schema == "public":
            return None
        current = getattr(request, "tenant", None)
        if current is not None and current.schema_name == schema:
            return None
        tenant = Client.objects.filter(schema_name=schema).first()
        if tenant is not None:
            connection.set_tenant(tenant)
            request.tenant = tenant
        return None


class SubscriptionGateMiddleware(MiddlewareMixin):
    """Blocks module APIs with 402 once a tenant's free trial has expired without an active subscription."""

    _EXEMPT_PREFIXES = (
        "/api/v1/core/auth/",
        "/api/v1/core/billing/",
        "/api/v1/core/onboarding/setup/",
    )

    def process_request(self, request):
        path = request.path or ""
        if not path.startswith("/api/v1/"):
            return None
        if path.startswith(self._EXEMPT_PREFIXES):
            return None
        if request.method in ("GET", "HEAD", "OPTIONS") and path.startswith("/api/v1/plugins/"):
            return None

        tenant = getattr(request, "tenant", None)
        if tenant is None or tenant.schema_name == "public":
            return None
        if tenant.trial_ends_on is not None and not tenant.is_in_trial and tenant.billing_status != "active":
            return JsonResponse(
                {"detail": "Your free trial has ended. Please activate a subscription in Settings -> Subscription & Payments."},
                status=402,
            )
        return None
