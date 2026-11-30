from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import Q, Sum
from django.middleware.csrf import get_token
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
from django_filters.rest_framework import DjangoFilterBackend
from django_tenants.utils import schema_context
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tenants.middleware import TENANT_COOKIE_NAME
from apps.tenants.models import Client

from .models import Account, Bill, Entity, Invoice, Item, JournalEntry, Party, Payment, SavedView, User
from .serializers import (
    AccountSerializer,
    AgingRowSerializer,
    BillSerializer,
    EntitySerializer,
    InvoiceSerializer,
    ItemSerializer,
    JournalEntrySerializer,
    LoginSerializer,
    PartySerializer,
    PaymentSerializer,
    SavedViewSerializer,
    SignupSerializer,
    TrialBalanceRowSerializer,
    UserSerializer,
)
from apps.access import permissions as access_permissions
from apps.access.catalog import resource
from apps.access.revert import restore_fields
from apps.core.reverts import reverse_posting


@resource("entity", "entities", open_operations=("view",))
class EntityViewSet(viewsets.ModelViewSet):
    """Legal entities/companies under this tenant (REQ-CORE-ENT-001)."""

    queryset = Entity.objects.all()
    serializer_class = EntitySerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["is_active"]

    def perform_create(self, serializer):
        tenant = getattr(self.request, "tenant", None)
        if tenant is not None and not getattr(tenant, "is_in_trial", False):
            from rest_framework.exceptions import ValidationError
            from .billing import MAX_ENTITIES_BY_TIER

            tier = getattr(tenant, "subscription_tier", "starter") or "starter"
            limit = MAX_ENTITIES_BY_TIER.get(tier, 1)
            if limit is not None and Entity.objects.filter(is_active=True).count() >= limit:
                raise ValidationError(
                    {"detail": f"Your '{tier}' plan allows up to {limit} active company entity. Upgrade in Settings -> Subscription & Payments."}
                )
        serializer.save()


@require_GET
@ensure_csrf_cookie
def csrf_view(request):
    """
    Sets the csrftoken cookie the SPA needs before it can POST to /login/
    (REST Framework's SessionAuthentication enforces CSRF like plain Django).
    Call this once on app boot, before attempting a login.
    """
    from django.http import JsonResponse

    return JsonResponse({"csrfToken": get_token(request)})


def _serialize_user_with_tenant(request, user):
    """
    Shared by LoginView and MeView so both return the same shape --
    active_packages drives the frontend's route/nav gating (technical.md
    §10.1), and it needs to be present immediately after login, not only on
    the next /me/ poll. request.tenant is set by django-tenants'
    TenantMainMiddleware for every request, so this is always the real
    purchased-package list, never something the client could spoof.
    """
    data = UserSerializer(user).data
    tenant = getattr(request, "tenant", None)
    data["tenant"] = {
        "name": (tenant.name if tenant else ""),
        "active_packages": (tenant.active_packages if tenant else []),
        "subscription_tier": (tenant.subscription_tier if tenant else None),
        "onboarding_completed": (bool(tenant.onboarding_completed) if tenant else True),
        "trial_ends_on": (tenant.trial_ends_on.isoformat() if tenant and tenant.trial_ends_on else None),
        "is_in_trial": (bool(tenant.is_in_trial) if tenant else False),
        "billing_status": (tenant.billing_status if tenant else "trialing"),
        "billing_period_end": (tenant.billing_period_end.isoformat() if tenant and tenant.billing_period_end else None),
    }
    # What this user may do right now (apps.access) -- the frontend offers
    # pages and buttons from this list; the API enforces it regardless.
    data["access"] = {
        "is_org_admin": access_permissions.is_org_admin(user),
        "actions": access_permissions.effective_codes(user, tenant),
    }
    return data


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data["username"]
        password = serializer.validated_data["password"]
        requested_tenant = (serializer.validated_data.get("tenant") or "").strip()

        matched_tenant = None
        user = None

        if requested_tenant:
            candidates = list(
                Client.objects.exclude(schema_name="public").filter(
                    Q(schema_name__iexact=requested_tenant) | Q(name__iexact=requested_tenant)
                )
            )
        else:
            current = getattr(request, "tenant", None)
            others = list(
                Client.objects.exclude(schema_name="public").exclude(
                    schema_name=(current.schema_name if current else "")
                )
            )
            candidates = ([current] if current and current.schema_name != "public" else []) + others

        for candidate in candidates:
            with schema_context(candidate.schema_name):
                found = authenticate(request, username=username, password=password)
                if found is None and "@" in username:
                    email_user = User.objects.filter(email__iexact=username).first()
                    if email_user is not None:
                        found = authenticate(request, username=email_user.username, password=password)
                if found is not None:
                    user = found
                    matched_tenant = candidate
                    break

        if user is None or matched_tenant is None:
            return Response({"detail": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

        connection.set_tenant(matched_tenant)
        request.tenant = matched_tenant
        login(request, user)
        response = Response(_serialize_user_with_tenant(request, user))
        response.set_cookie(
            TENANT_COOKIE_NAME,
            matched_tenant.schema_name,
            httponly=True,
            samesite="Lax",
        )
        return response


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(TENANT_COOKIE_NAME)
        return response


class SignupView(APIView):
    """Self-serve tenant registration: creates a 1-month trial tenant + admin user and signs them in."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        import re
        from datetime import timedelta

        from apps.tenants.models import Domain

        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        company_name = serializer.validated_data["company_name"].strip()
        username = serializer.validated_data["username"].strip()
        email = serializer.validated_data.get("email", "").strip()
        password = serializer.validated_data["password"]
        plan = serializer.validated_data.get("plan", "starter")

        with schema_context("public"):
            base_slug = re.sub(r"[^a-z0-9]+", "_", company_name.lower()).strip("_") or "company"
            base_slug = base_slug[:40]
            schema_name = base_slug
            suffix = 1
            while Client.objects.filter(schema_name=schema_name).exists():
                suffix += 1
                schema_name = f"{base_slug[:34]}_{suffix}"

            tenant = Client.objects.create(
                schema_name=schema_name,
                name=company_name,
                subscription_tier=plan,
                onboarding_completed=False,
                trial_ends_on=timezone.localdate() + timedelta(days=30),
            )
            Domain.objects.create(
                domain=f"{schema_name}.erpintel.local",
                tenant=tenant,
                is_primary=True,
            )

        with schema_context(tenant.schema_name):
            Entity.objects.create(name=company_name, code="HQ", currency="TRY", is_active=True)
            user = User.objects.create_superuser(
                username=username,
                email=email,
                password=password,
            )

        connection.set_tenant(tenant)
        request.tenant = tenant
        login(request, user)

        from django.core.signing import dumps
        import threading

        token = dumps({"schema": tenant.schema_name, "user_id": user.id}, salt="erpintel-email-confirm")
        origin = (request.headers.get("Origin") or "http://localhost:5173").rstrip("/")
        confirmation_url = f"{origin}/confirm-email?token={token}"
        email_sent = bool(email)
        if email:
            threading.Thread(
                target=_send_signup_confirmation_email,
                kwargs={
                    "recipient": email,
                    "company_name": company_name,
                    "username": username,
                    "confirmation_url": confirmation_url,
                },
                daemon=True,
            ).start()

        threading.Thread(
            target=_send_admin_signup_notification,
            kwargs={
                "company_name": company_name,
                "username": username,
                "email": email,
                "plan": plan,
                "schema_name": tenant.schema_name,
            },
            daemon=True,
        ).start()

        payload = _serialize_user_with_tenant(request, user)
        payload["email_sent"] = email_sent

        response = Response(payload, status=status.HTTP_201_CREATED)
        response.set_cookie(
            TENANT_COOKIE_NAME,
            tenant.schema_name,
            httponly=True,
            samesite="Lax",
        )
        return response


def _send_signup_confirmation_email(*, recipient: str, company_name: str, username: str, confirmation_url: str) -> bool:
    import os
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

def _send_erpintel_email(recipient: str, subject: str, plain: str, html: str) -> bool:
    import os
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.utils import formatdate, make_msgid
    from django.conf import settings

    if not recipient:
        return False

    smtp_host = (getattr(settings, "ERPINTEL_SMTP_HOST", "") or os.environ.get("ERPINTEL_SMTP_HOST", "smtp.cloudflare.com")).strip()
    smtp_port = int(getattr(settings, "ERPINTEL_SMTP_PORT", 0) or os.environ.get("ERPINTEL_SMTP_PORT", "587") or 587)
    sender = (getattr(settings, "ERPINTEL_SMTP_USER", "") or os.environ.get("ERPINTEL_SMTP_USER", "support@erpintel.net")).strip()
    smtp_pass = (getattr(settings, "ERPINTEL_SMTP_PASS", "") or os.environ.get("ERPINTEL_SMTP_PASS", "")).strip()
    if not smtp_pass:
        return False

    msg = MIMEMultipart("alternative")
    msg["From"] = "ERPIntel <support@erpintel.net>"
    msg["Reply-To"] = "support@erpintel.net"
    msg["To"] = recipient
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="erpintel.net")
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15) as server:
                server.ehlo()
                server.login(sender, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(sender, smtp_pass)
                server.send_message(msg)
        return True
    except Exception:
        return False


def _send_signup_confirmation_email(recipient: str, username: str, company_name: str, confirmation_url: str) -> bool:
    plain = (
        f"Merhaba {username},\n\n"
        f"{company_name} için ERPIntel hesabınız oluşturuldu.\n"
        f"Hesabınızı onaylamak için aşağıdaki bağlantıya tıklayın:\n{confirmation_url}\n\n"
        "Destek: support@erpintel.net • https://erpintel.net"
    )
    html = (
        f"<div style=\"font-family:'Segoe UI',sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:10px;\">"
        f"<h2 style=\"color:#1b365d;margin-top:0;\">ERPIntel'e Hoş Geldiniz</h2>"
        f"<p>Sayın <strong>{username}</strong>, <strong>{company_name}</strong> için 1 aylık ücretsiz deneme hesabınız hazır.</p>"
        f"<p style=\"margin:24px 0;\"><a href=\"{confirmation_url}\" style=\"background:#2563eb;color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600;\">E-posta Adresimi Onayla →</a></p>"
        f"<p style=\"font-size:12px;color:#64748b;\">Bağlantı çalışmazsa bu adresi tarayıcınıza yapıştırın:<br/>{confirmation_url}</p>"
        f"<p style=\"font-size:12px;color:#64748b;margin-top:16px;\">ERPIntel • <a href=\"https://erpintel.net\">https://erpintel.net</a> • support@erpintel.net</p>"
        f"</div>"
    )
    return _send_erpintel_email(recipient, "ERPIntel | Hesabınızı Onaylayın (1 Aylık Ücretsiz Deneme)", plain, html)


def _send_admin_signup_notification(
    company_name: str, username: str, email: str, plan: str, schema_name: str
) -> bool:
    plain = (
        "Yeni ERPIntel kullanıcısı kayıt oldu:\n\n"
        f"Şirket: {company_name}\n"
        f"Kullanıcı Adı: {username}\n"
        f"E-posta: {email or 'Belirtilmedi'}\n"
        f"Plan: {plan}\n"
        f"Şema: {schema_name}\n"
    )
    html = (
        "<div style=\"font-family:'Segoe UI',sans-serif;max-width:520px;margin:0 auto;padding:20px;border:1px solid #e2e8f0;border-radius:10px;\">"
        "<h2 style=\"color:#1b365d;margin-top:0;\">Yeni Kullanıcı Kaydı</h2>"
        f"<p><strong>Şirket:</strong> {company_name}</p>"
        f"<p><strong>Kullanıcı Adı:</strong> {username}</p>"
        f"<p><strong>E-posta:</strong> {email or 'Belirtilmedi'}</p>"
        f"<p><strong>Seçilen Plan:</strong> {plan}</p>"
        f"<p><strong>Tenant Şeması:</strong> <code>{schema_name}</code></p>"
        "</div>"
    )
    return _send_erpintel_email("support@erpintel.net", f"ERPIntel | Yeni Kayıt: {company_name} ({plan})", plain, html)


class ConfirmEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        from django.core.signing import BadSignature, SignatureExpired, loads

        token = (request.query_params.get("token") or "").strip()
        if not token:
            return Response({"detail": "Missing confirmation token."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            data = loads(token, salt="erpintel-email-confirm", max_age=60 * 60 * 24 * 7)
        except SignatureExpired:
            return Response({"detail": "Confirmation link expired."}, status=status.HTTP_400_BAD_REQUEST)
        except BadSignature:
            return Response({"detail": "Invalid confirmation token."}, status=status.HTTP_400_BAD_REQUEST)

        tenant = Client.objects.filter(schema_name=data.get("schema")).first()
        if tenant is None:
            return Response({"detail": "Tenant not found."}, status=status.HTTP_404_NOT_FOUND)

        with schema_context(tenant.schema_name):
            user = User.objects.filter(id=data.get("user_id")).first()
            if user is None:
                return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)
            if not user.is_active:
                user.is_active = True
                user.save(update_fields=["is_active"])

        return Response({"confirmed": True, "username": user.username, "company": tenant.name})


def _send_password_reset_email(recipient: str, username: str, company_name: str, reset_url: str) -> bool:
    plain = (
        f"Merhaba {username},\n\n"
        f"{company_name} ERPIntel hesabınız için şifre sıfırlama talebi alındı.\n"
        f"Yeni şifre belirlemek için aşağıdaki bağlantıya tıklayın (1 saat geçerlidir):\n{reset_url}\n\n"
        "Bu talebi siz oluşturmadıysanız bu e-postayı dikkate almayın.\n"
        "Destek: support@erpintel.net • https://erpintel.net"
    )
    html = (
        "<div style=\"font-family:'Segoe UI',sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:10px;\">"
        "<h2 style=\"color:#1b365d;margin-top:0;\">Şifre Sıfırlama</h2>"
        f"<p>Merhaba <strong>{username}</strong>, <strong>{company_name}</strong> hesabınız için şifre sıfırlama talebi aldık.</p>"
        f"<p style=\"margin:24px 0;\"><a href=\"{reset_url}\" style=\"background:#2563eb;color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:600;\">Yeni Şifre Belirle →</a></p>"
        f"<p style=\"font-size:12px;color:#64748b;\">Bağlantı 1 saat geçerlidir. Çalışmazsa bu adresi tarayıcınıza yapıştırın:<br/>{reset_url}</p>"
        "<p style=\"font-size:12px;color:#64748b;margin-top:16px;\">ERPIntel • <a href=\"https://erpintel.net\">https://erpintel.net</a> • support@erpintel.net</p>"
        "</div>"
    )
    return _send_erpintel_email(recipient, "ERPIntel | Şifre Sıfırlama Talebi", plain, html)


class ForgotPasswordView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        import threading
        from django.core.signing import dumps

        ident = str(request.data.get("identifier") or request.data.get("email") or request.data.get("username") or "").strip()
        if not ident:
            return Response({"detail": "Please enter your email or username."}, status=status.HTTP_400_BAD_REQUEST)

        origin = (request.META.get("HTTP_ORIGIN") or request.build_absolute_uri("/").rstrip("/")).rstrip("/")
        candidates = list(Client.objects.exclude(schema_name="public"))

        for candidate in candidates:
            with schema_context(candidate.schema_name):
                u = User.objects.filter(Q(email__iexact=ident) | Q(username__iexact=ident), is_active=True).first()
                if u is not None and u.email:
                    token = dumps({"schema": candidate.schema_name, "user_id": u.id}, salt="erpintel-password-reset")
                    reset_url = f"{origin}/reset-password?token={token}"
                    threading.Thread(
                        target=_send_password_reset_email,
                        args=(u.email, u.username, candidate.name, reset_url),
                        daemon=True,
                    ).start()
                    break

        return Response({"sent": True})


class ResetPasswordView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        from django.core.signing import BadSignature, SignatureExpired, loads

        token = str(request.data.get("token") or "").strip()
        new_password = str(request.data.get("new_password") or "")
        if not token:
            return Response({"detail": "Missing reset token."}, status=status.HTTP_400_BAD_REQUEST)
        if len(new_password) < 6:
            return Response({"detail": "New password must be at least 6 characters."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            data = loads(token, salt="erpintel-password-reset", max_age=3600)
        except SignatureExpired:
            return Response({"detail": "Password reset link expired."}, status=status.HTTP_400_BAD_REQUEST)
        except BadSignature:
            return Response({"detail": "Invalid password reset token."}, status=status.HTTP_400_BAD_REQUEST)

        tenant = Client.objects.filter(schema_name=data.get("schema")).first()
        if tenant is None:
            return Response({"detail": "Tenant not found."}, status=status.HTTP_404_NOT_FOUND)

        with schema_context(tenant.schema_name):
            user = User.objects.filter(id=data.get("user_id")).first()
            if user is None:
                return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)
            user.set_password(new_password)
            user.save()

        return Response({"reset": True, "username": user.username})


_EUROPEAN_COUNTRY_LOCALES = {
    "AL": "sq", "AD": "es", "AT": "de", "BE": "fr", "BA": "hr", "BG": "bg",
    "BY": "en", "CH": "de", "CY": "el", "CZ": "cs", "DE": "de", "DK": "da",
    "EE": "et", "ES": "es", "FI": "fi", "FR": "fr", "GB": "en", "GR": "el",
    "HR": "hr", "HU": "hu", "IE": "en", "IS": "is", "IT": "it", "LI": "de",
    "LT": "lt", "LU": "fr", "LV": "lv", "MC": "fr", "MD": "ro", "ME": "hr",
    "MK": "mk", "MT": "en", "NL": "nl", "NO": "nb", "PL": "pl", "PT": "pt",
    "RO": "ro", "RS": "hr", "SE": "sv", "SI": "sl", "SK": "sk", "SM": "it",
    "UA": "uk", "VA": "it", "XK": "sq",
}


class GeoContextView(APIView):
    """Detects visitor country (via Cloudflare CF-IPCountry) to select European/Turkish language and pricing."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        country = (
            request.query_params.get("country")
            or request.headers.get("CF-IPCountry")
            or ""
        ).strip().upper()

        if not country or country in ("XX", "T1"):
            accept = (request.headers.get("Accept-Language") or "").lower()
            if accept.startswith("tr"):
                country = "TR"
            else:
                lang_prefix = accept.split(",")[0].split("-")[0].strip()
                for c_code, loc in _EUROPEAN_COUNTRY_LOCALES.items():
                    if loc == lang_prefix:
                        country = c_code
                        break
                if not country:
                    country = "US"

        if country == "TR":
            region, currency, locale = "tr", "TRY", "tr"
        elif country in _EUROPEAN_COUNTRY_LOCALES:
            region, currency, locale = "eu", "EUR", _EUROPEAN_COUNTRY_LOCALES[country]
        else:
            region, currency, locale = "global", "USD", "en"

        return Response(
            {
                "country": country,
                "region": region,
                "currency": currency,
                "suggested_locale": locale,
            }
        )


class ContactMessageView(APIView):
    """Public contact form endpoint that forwards inquiries to support@erpintel.net."""

    permission_classes = [permissions.AllowAny]

    def post(self, request):
        import os
        from django.conf import settings
        from django.core.mail import EmailMessage, get_connection

        name = (request.data.get("name") or "").strip()
        message = (request.data.get("message") or "").strip()
        company = (request.data.get("company") or "").strip()
        email = (request.data.get("email") or "").strip()
        phone = (request.data.get("phone") or "").strip()

        if not name or not message:
            return Response(
                {"detail": "Name and message are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        subject = f"[ERPIntel Contact] {name}" + (f" ({company})" if company else "")
        body = (
            f"Name: {name}\n"
            f"Company: {company or '-'}\n"
            f"Email: {email or '-'}\n"
            f"Phone: {phone or '-'}\n\n"
            f"Message:\n{message}\n"
        )
        conn = get_connection(
            host=os.environ.get("EMAIL_HOST") or settings.EMAIL_HOST,
            port=int(os.environ.get("EMAIL_PORT") or settings.EMAIL_PORT or 587),
            username=os.environ.get("EMAIL_HOST_USER") or settings.EMAIL_HOST_USER,
            password=os.environ.get("EMAIL_HOST_PASSWORD") or settings.EMAIL_HOST_PASSWORD,
            use_tls=(os.environ.get("EMAIL_USE_TLS", "True").lower() == "true"),
            timeout=10,
        )
        mail = EmailMessage(
            subject=subject,
            body=body,
            from_email=os.environ.get("DEFAULT_FROM_EMAIL") or settings.DEFAULT_FROM_EMAIL,
            to=["support@erpintel.net"],
            reply_to=[email] if email else None,
            connection=conn,
        )
        try:
            mail.send(fail_silently=False)
        except Exception as exc:
            import logging

            logging.getLogger(__name__).warning(
                "Contact email delivery failed (SMTP not configured?): %s\n%s",
                exc,
                body,
            )
        return Response({"sent": True}, status=status.HTTP_200_OK)


class MeView(APIView):
    # Explicit AllowAny: the global default (IsAuthenticated) would otherwise
    # reject an anonymous request with 403 before this view body ever runs,
    # masking the intended 401 "no session yet" response the frontend's
    # fetchMe() distinguishes from an actual permission error.
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"detail": "Not authenticated."}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(_serialize_user_with_tenant(request, request.user))

    def patch(self, request):
        if not request.user.is_authenticated:
            return Response({"detail": "Not authenticated."}, status=status.HTTP_401_UNAUTHORIZED)

        user = request.user
        update_fields = []
        for field in ("first_name", "last_name", "email"):
            if field in request.data:
                setattr(user, field, str(request.data.get(field) or "").strip())
                update_fields.append(field)

        if "preferred_locale" in request.data:
            loc = str(request.data.get("preferred_locale") or "").strip().lower()
            if loc in ("tr", "en"):
                user.preferred_locale = loc
                update_fields.append("preferred_locale")

        new_password = request.data.get("new_password")
        if new_password:
            current_password = str(request.data.get("current_password") or "")
            if not user.check_password(current_password):
                return Response({"detail": "Current password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
            if len(str(new_password)) < 6:
                return Response({"detail": "New password must be at least 6 characters."}, status=status.HTTP_400_BAD_REQUEST)
            from django.contrib.auth import update_session_auth_hash

            user.set_password(str(new_password))
            user.save()
            update_session_auth_hash(request, user)
        elif update_fields:
            user.save(update_fields=update_fields)

        return Response(_serialize_user_with_tenant(request, user))


@resource("item", "item_catalog")
class ItemViewSet(viewsets.ModelViewSet):
    """Product/service master data (REQ-INV-001) -- Core, not package-gated,
    since Purchasing/Inventory/Sales all need to reference the same catalog
    regardless of which of those packages a tenant has purchased."""

    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["is_active"]


@resource("account", "general_ledger")
class AccountViewSet(viewsets.ModelViewSet):
    """Chart of Accounts (REQ-CORE-GL-001)."""

    queryset = Account.objects.all()
    serializer_class = AccountSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["entity", "account_type", "is_active"]


@resource("journal_entry", "general_ledger", revert={"post_entry": reverse_posting})
class JournalEntryViewSet(viewsets.ModelViewSet):
    """
    Journal entries (REQ-CORE-GL-002). Entries are created as drafts via the
    standard `create` action; posting is a deliberate separate step
    (`POST /journal-entries/{id}/post_entry/`) so a draft can still be
    corrected freely, while a posted entry never can (JournalEntry.post()).
    """

    queryset = JournalEntry.objects.prefetch_related("lines__account").all()
    serializer_class = JournalEntrySerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["entity", "status", "date"]

    @action(detail=True, methods=["post"])
    def post_entry(self, request, pk=None):
        entry = self.get_object()
        if entry.status == JournalEntry.POSTED:
            return Response({"detail": "Already posted."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            entry.post()
        except Exception as exc:  # ValidationError -> 400, not 500
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(JournalEntrySerializer(entry).data)


@resource("trial_balance", "general_ledger", description="Trial balance: total debits and credits per account, for one entity or consolidated.")
class TrialBalanceView(APIView):
    """
    REQ-CORE-GL-006: trial balance. Deliberately a plain deterministic
    aggregation query, not something the AI layer computes free-form — this
    is exactly the kind of figure that belongs behind the semantic layer
    (technical.md §8.2) once ai_core exists; today it's the one and only
    source of truth this number comes from.

    REQ-CORE-ENT-001/002: `?entity=<id>` scopes to one entity's own ledger
    (required for a single-entity view, since Account.code is only unique
    per-entity now, not tenant-wide). `?consolidated=true` instead sums
    every active entity's posted balances together, grouped by account code
    -- which assumes every entity was seeded from the same Tekdüzen Hesap
    Planı template (true for every entity created through this app's normal
    onboarding flow, since there's only one COA seed command). Accounts
    flagged `is_intercompany` are dropped entirely from the consolidated
    total rather than matched and netted transaction-by-transaction -- a
    real simplification of proper consolidation elimination accounting,
    same as the account-level docstring already flags.
    """

    def get(self, request):
        base = Account.objects.filter(journal_lines__journal_entry__status=JournalEntry.POSTED)

        consolidated = request.query_params.get("consolidated") == "true"
        if consolidated:
            base = base.exclude(is_intercompany=True)
        else:
            entity_id = request.query_params.get("entity")
            if not entity_id:
                return Response(
                    {"detail": "Pass ?entity=<id> for a single entity's trial balance, or ?consolidated=true."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            base = base.filter(entity_id=entity_id)

        rows = (
            base.values("code", "name", "account_type")
            .annotate(total_debit=Sum("journal_lines__debit"), total_credit=Sum("journal_lines__credit"))
            .order_by("code")
        )
        return Response(TrialBalanceRowSerializer(rows, many=True).data)


@resource("party", "receivables_payables")
class PartyViewSet(viewsets.ModelViewSet):
    """Unified Customer/Vendor record (REQ-CORE-AR-*/AP-*)."""

    queryset = Party.objects.all()
    serializer_class = PartySerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["entity", "party_type", "is_active"]


class SendableDocumentMixin:
    """
    Shared `send_document` action for Invoice/Bill viewsets -- moves a draft
    to `sent` via FinancialDocument.mark_sent() (models.py), the one
    sanctioned transition out of draft, mirroring JournalEntryViewSet's
    post_entry action for the same "draft is freely editable, anything past
    it isn't" shape.
    """

    @action(detail=True, methods=["post"])
    def send_document(self, request, pk=None):
        obj = self.get_object()
        try:
            obj.mark_sent()
        except ValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(obj).data)


@resource("invoice", "receivables_payables", revert={"send_document": restore_fields("status")})
class InvoiceViewSet(SendableDocumentMixin, viewsets.ModelViewSet):
    """Customer invoices (REQ-CORE-AR-001/002). An invoice has no `entity`
    field of its own -- it's derived from `party.entity` (REQ-CORE-ENT-001),
    since a Party already belongs to exactly one entity's books."""

    queryset = Invoice.objects.select_related("party").prefetch_related("lines", "payments").all()
    serializer_class = InvoiceSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status", "party"]

    def get_queryset(self):
        qs = super().get_queryset()
        entity_id = self.request.query_params.get("entity")
        if entity_id:
            qs = qs.filter(party__entity_id=entity_id)
        return qs


@resource("bill", "receivables_payables", revert={"send_document": restore_fields("status")})
class BillViewSet(SendableDocumentMixin, viewsets.ModelViewSet):
    """Vendor bills (REQ-CORE-AP-001/002). Same derived-entity note as
    InvoiceViewSet applies here."""

    queryset = Bill.objects.select_related("party").prefetch_related("lines", "payments").all()
    serializer_class = BillSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["status", "party"]

    def get_queryset(self):
        qs = super().get_queryset()
        entity_id = self.request.query_params.get("entity")
        if entity_id:
            qs = qs.filter(party__entity_id=entity_id)
        return qs


@resource("payment", "receivables_payables")
class PaymentViewSet(viewsets.ModelViewSet):
    """
    Payments against an Invoice or Bill (REQ-CORE-AR-002/REQ-CORE-AP-002).
    Creating one triggers Payment.save() -> target.recompute_status(), so the
    parent document's status/balance is always current immediately after.
    """

    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["invoice", "bill"]

    def perform_destroy(self, instance):
        # The mirror of Payment.save(): removing a payment (directly, or by
        # reverting the action that recorded it) must move the document's
        # status back too, or it would stay "paid" with money still owed.
        target = instance.invoice or instance.bill
        instance.delete()
        target.recompute_status()


class IsSavedViewOwnerForWrite(permissions.BasePermission):
    """REQ-CORE-UX-003: anyone who can see a view (own or shared) can read
    it; only its creator can update/delete it, shared or not -- there's no
    broader view-level ACL in this pass (see SavedView's docstring)."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner_id == request.user.id


class SavedViewViewSet(viewsets.ModelViewSet):
    """REQ-CORE-UX-003: personal + shared saved column configurations for
    DataTable.vue screens. `?screen_key=items` scopes the list to one
    screen -- the frontend always passes it; without it a user would see
    every saved view across every screen mixed together, which isn't a
    useful listing for the "pick a variant" dropdown it feeds."""

    permission_classes = [permissions.IsAuthenticated, IsSavedViewOwnerForWrite]
    serializer_class = SavedViewSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["screen_key"]

    def get_queryset(self):
        # Never client-filterable beyond screen_key -- ownership scoping
        # happens here, not via a query param, so a user can't request
        # someone else's personal views by guessing an owner id.
        return SavedView.objects.filter(
            Q(owner=self.request.user) | Q(is_shared=True)
        ).select_related("owner")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


def _build_aging_rows(queryset):
    """
    Shared bucketing logic for AR/AP aging (REQ-CORE-AR-003/REQ-CORE-AP-002).
    Iterates in Python over a prefetched queryset rather than annotating
    Sum() over `lines` and `payments` in one query -- see FinancialDocument's
    docstring (models.py) for why that join would silently double-count.
    """
    today = timezone.localdate()
    rows = []
    for doc in queryset:
        balance = doc.balance_due
        if balance <= 0:
            continue
        days_overdue = (today - doc.due_date).days
        if days_overdue <= 0:
            bucket = "current"
        elif days_overdue <= 30:
            bucket = "1-30"
        elif days_overdue <= 60:
            bucket = "31-60"
        elif days_overdue <= 90:
            bucket = "61-90"
        else:
            bucket = "90+"
        rows.append(
            {
                "document_id": doc.id,
                "party_name": doc.party.name,
                "due_date": doc.due_date,
                "balance_due": balance,
                "days_overdue": max(days_overdue, 0),
                "bucket": bucket,
            }
        )
    return rows


@resource("ar_aging", "receivables_payables", description="Receivables aging: unpaid customer invoices bucketed by days overdue.")
class ARAgingView(APIView):
    """REQ-CORE-AR-003: AR aging report, bucketed by days overdue.
    Optional `?entity=<id>` scopes to one entity (via party.entity);
    omitted means every entity's overdue invoices together."""

    def get(self, request):
        queryset = Invoice.objects.filter(
            status__in=[Invoice.SENT, Invoice.PARTIALLY_PAID]
        ).select_related("party").prefetch_related("lines", "payments")
        entity_id = request.query_params.get("entity")
        if entity_id:
            queryset = queryset.filter(party__entity_id=entity_id)
        return Response(AgingRowSerializer(_build_aging_rows(queryset), many=True).data)


@resource("ap_aging", "receivables_payables", description="Payables aging: unpaid vendor bills bucketed by days overdue.")
class APAgingView(APIView):
    """REQ-CORE-AP-002: AP aging report, bucketed by days overdue.
    Optional `?entity=<id>` scopes to one entity (via party.entity);
    omitted means every entity's overdue bills together."""

    def get(self, request):
        queryset = Bill.objects.filter(
            status__in=[Bill.SENT, Bill.PARTIALLY_PAID]
        ).select_related("party").prefetch_related("lines", "payments")
        entity_id = request.query_params.get("entity")
        if entity_id:
            queryset = queryset.filter(party__entity_id=entity_id)
        return Response(AgingRowSerializer(_build_aging_rows(queryset), many=True).data)
