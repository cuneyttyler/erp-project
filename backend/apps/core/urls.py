from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import analytics, billing, onboarding, views

router = DefaultRouter()
router.register("entities", views.EntityViewSet, basename="entity")
router.register("items", views.ItemViewSet, basename="item")
router.register("accounts", views.AccountViewSet, basename="account")
router.register("journal-entries", views.JournalEntryViewSet, basename="journal-entry")
router.register("parties", views.PartyViewSet, basename="party")
router.register("invoices", views.InvoiceViewSet, basename="invoice")
router.register("bills", views.BillViewSet, basename="bill")
router.register("payments", views.PaymentViewSet, basename="payment")
router.register("saved-views", views.SavedViewViewSet, basename="saved-view")

urlpatterns = [
    path("auth/csrf/", views.csrf_view, name="csrf"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/signup/", views.SignupView.as_view(), name="signup"),
    path("auth/confirm-email/", views.ConfirmEmailView.as_view(), name="confirm-email"),
    path("auth/forgot-password/", views.ForgotPasswordView.as_view(), name="forgot-password"),
    path("auth/reset-password/", views.ResetPasswordView.as_view(), name="reset-password"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("geo/", views.GeoContextView.as_view(), name="geo"),
    path("contact/", views.ContactMessageView.as_view(), name="contact"),
    path("analytics/track/", analytics.TrackVisitView.as_view(), name="analytics-track"),
    path("analytics/traffic/", analytics.TrafficStatsView.as_view(), name="analytics-traffic"),
    path("onboarding/setup/", onboarding.OnboardingSetupView.as_view(), name="onboarding-setup"),
    path("onboarding/import/", onboarding.DataImportView.as_view(), name="onboarding-import"),
    path("billing/", billing.BillingStatusView.as_view(), name="billing-status"),
    path("billing/subscribe/", billing.BillingSubscribeView.as_view(), name="billing-subscribe"),
    path("billing/addons/", billing.AddonCheckoutView.as_view(), name="billing-addons"),
    path("billing/cancel/", billing.BillingCancelView.as_view(), name="billing-cancel"),
    path("billing/paddle/webhook/", billing.PaddleWebhookView.as_view(), name="paddle-webhook"),
    path("reports/trial-balance/", views.TrialBalanceView.as_view(), name="trial-balance"),
    path("reports/ar-aging/", views.ARAgingView.as_view(), name="ar-aging"),
    path("reports/ap-aging/", views.APAgingView.as_view(), name="ap-aging"),
    path("", include(router.urls)),
]
