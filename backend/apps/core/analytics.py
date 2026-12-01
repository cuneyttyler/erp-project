"""Incoming web traffic tracking and admin-only analytics API."""

import hashlib
from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate, TruncHour
from django.utils import timezone
from django_tenants.utils import get_tenant_model, schema_context
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.access import permissions as access_permissions

from .models import SiteVisit


def _analytics_schema() -> str:
    Tenant = get_tenant_model()
    if Tenant.objects.filter(schema_name="testfirm").exists():
        return "testfirm"
    first = Tenant.objects.exclude(schema_name="public").values_list("schema_name", flat=True).first()
    return first or "public"


def _client_ip(request) -> str:
    for header in ("HTTP_CF_CONNECTING_IP", "HTTP_X_FORWARDED_FOR", "REMOTE_ADDR"):
        val = (request.META.get(header) or "").strip()
        if val:
            return val.split(",")[0].strip()
    return ""


class TrackVisitView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and (
            user.is_staff or user.is_superuser or getattr(user, "is_org_admin", False)
        ):
            return Response(status=status.HTTP_204_NO_CONTENT)
        path = str(request.data.get("path") or "/").strip()[:255] or "/"
        referrer = str(request.data.get("referrer") or "").strip()[:512]
        country = (request.META.get("HTTP_CF_IPCOUNTRY") or "").strip().upper()[:8]
        if country in ("XX", "T1"):
            country = ""
        ip = _client_ip(request)
        ip_hash = hashlib.sha256(ip.encode("utf-8")).hexdigest()[:32] if ip else ""
        ua = (request.META.get("HTTP_USER_AGENT") or "").strip()[:255]

        with schema_context(_analytics_schema()):
            SiteVisit.objects.create(
                path=path,
                country=country,
                ip_hash=ip_hash,
                referrer=referrer,
                user_agent=ua,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TrafficStatsView(APIView):
    permission_classes = [permissions.IsAuthenticated, access_permissions.IsOrgAdmin]

    def get(self, request):
        try:
            days = max(1, min(90, int(request.query_params.get("days", 7))))
        except (TypeError, ValueError):
            days = 7

        now = timezone.now()
        since = now - timedelta(days=days)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        with schema_context(_analytics_schema()):
            qs = SiteVisit.objects.filter(created_at__gte=since)
            total_visits = qs.count()
            unique_visitors = qs.exclude(ip_hash="").values("ip_hash").distinct().count()
            today_visits = SiteVisit.objects.filter(created_at__gte=today_start).count()
            countries_count = qs.exclude(country="").values("country").distinct().count()

            by_day = [
                {
                    "date": row["day"].strftime("%Y-%m-%d") if row["day"] else "",
                    "visits": row["visits"],
                    "unique": row["unique"],
                }
                for row in qs.annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(visits=Count("id"), unique=Count("ip_hash", distinct=True))
                .order_by("day")
            ]

            last_24h = now - timedelta(hours=24)
            by_hour = [
                {
                    "hour": row["hr"].strftime("%H:00") if row["hr"] else "",
                    "visits": row["visits"],
                }
                for row in SiteVisit.objects.filter(created_at__gte=last_24h)
                .annotate(hr=TruncHour("created_at"))
                .values("hr")
                .annotate(visits=Count("id"))
                .order_by("hr")
            ]

            by_country = [
                {"country": row["country"] or "Unknown", "visits": row["visits"]}
                for row in qs.values("country").annotate(visits=Count("id")).order_by("-visits")[:15]
            ]

            top_paths = [
                {"path": row["path"], "visits": row["visits"]}
                for row in qs.values("path").annotate(visits=Count("id")).order_by("-visits")[:15]
            ]

            recent = [
                {
                    "created_at": v.created_at.isoformat(),
                    "path": v.path,
                    "country": v.country or "—",
                    "referrer": v.referrer,
                }
                for v in qs[:25]
            ]

        return Response({
            "days": days,
            "summary": {
                "total_visits": total_visits,
                "unique_visitors": unique_visitors,
                "today_visits": today_visits,
                "countries_count": countries_count,
            },
            "by_day": by_day,
            "by_hour": by_hour,
            "by_country": by_country,
            "top_paths": top_paths,
            "recent": recent,
        })
