from django.db import models
from django.utils import timezone
from django_tenants.models import DomainMixin, TenantMixin


class Client(TenantMixin):
    """
    The tenant registry entity — technical.md §5 `Tenant`. Lives in the shared
    public schema; every other app's tables live inside this tenant's own
    Postgres schema (technical.md §3 schema-per-tenant decision).
    """

    STARTER = "starter"
    GROWTH = "growth"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
    SUBSCRIPTION_TIER_CHOICES = [
        (STARTER, "Starter"),
        (GROWTH, "Growth"),
        (PROFESSIONAL, "Professional"),
        (ENTERPRISE, "Enterprise"),
    ]

    name = models.CharField(max_length=255)
    subscription_tier = models.CharField(
        max_length=20, choices=SUBSCRIPTION_TIER_CHOICES, default=STARTER
    )
    locale = models.CharField(max_length=10, default="tr")
    # Which packages this tenant has purchased (product.md §6.2 / requirements.md §5).
    # The frontend uses this list to decide which package modules to lazy-load
    # (technical.md §10.1) and the backend uses it to gate package API access.
    active_packages = models.JSONField(default=list, blank=True)
    onboarding_completed = models.BooleanField(default=False)
    trial_ends_on = models.DateField(null=True, blank=True)
    billing_status = models.CharField(
        max_length=20,
        choices=[
            ("trialing", "Trialing"),
            ("active", "Active"),
            ("past_due", "Past Due"),
            ("cancelled", "Cancelled"),
        ],
        default="trialing",
    )
    billing_period_end = models.DateField(null=True, blank=True)
    iyzico_customer_ref = models.CharField(max_length=120, blank=True)
    iyzico_subscription_ref = models.CharField(max_length=120, blank=True)
    billing_history = models.JSONField(default=list, blank=True)
    extra_plugin_slots = models.PositiveIntegerField(default=0)
    created_on = models.DateField(auto_now_add=True)

    auto_create_schema = True

    @property
    def is_in_trial(self) -> bool:
        return bool(self.trial_ends_on and self.trial_ends_on >= timezone.localdate())

    def __str__(self) -> str:
        return self.name


class Domain(DomainMixin):
    """Maps a hostname to a Client — required by django-tenants."""
