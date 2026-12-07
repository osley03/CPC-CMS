from django.db import connection
from django.db.utils import OperationalError
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_GET
from drf_spectacular.views import SpectacularAPIView
from rest_framework.routers import DefaultRouter

from apps.accounts import views
from apps.accounts.profiles import ProfileView
from apps.administration.api import AuditEvents, Catalogue, Categories, Committees, ConsumerFeedback, ConsumerRegistry, Departments, Districts, ManagedAccounts, Offices, SystemHealth
from apps.complaints.api import ComplaintViewSet
from apps.casework.escalations import Escalations
from apps.notifications.api import NoticeList, NoticeRead, NoticeReadAll, NoticeSummary
from apps.casework.inbox import CaseworkInbox
from apps.complaints.approval_inbox import ApprovalInbox
from apps.education.api import EditorialViewSet, PublicArticleViewSet
from apps.reporting.api import OperationsReport
from apps.recalls.api import Alerts, Recalls
from apps.legal.api import Templates
from apps.partners.api import Organisations, StakeholderRecords, SupplierDisclosures

router = DefaultRouter()
router.register("escalations", Escalations, basename="escalations")
router.register("complaints", ComplaintViewSet, basename="complaints")
router.register("categories", Catalogue, basename="category-catalogue")
router.register("settings/categories", Categories, basename="managed-categories")
router.register("settings/departments", Departments, basename="managed-departments")
router.register("settings/districts", Districts, basename="managed-districts")
router.register("settings/offices", Offices, basename="managed-offices")
router.register("settings/accounts", ManagedAccounts, basename="managed-accounts")
router.register("settings/audit", AuditEvents, basename="audit-events")
router.register("consumer-registry", ConsumerRegistry, basename="consumer-registry")
router.register("consumer-feedback", ConsumerFeedback, basename="consumer-feedback")
router.register("committees", Committees, basename="committees")
router.register("articles", PublicArticleViewSet, basename="articles")
router.register("legal-templates", Templates, basename="legal-templates")
router.register("recalls", Recalls, basename="recalls")
router.register("recall-alerts", Alerts, basename="recall-alerts")
router.register("editorial", EditorialViewSet, basename="editorial")
router.register("organisations", Organisations, basename="organisations")
router.register("stakeholder-records", StakeholderRecords, basename="stakeholder-records")
router.register("supplier-disclosures", SupplierDisclosures, basename="supplier-disclosures")


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except OperationalError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("health/", health),
    path("api/v1/session/", views.session),
    path("api/v1/profile/", ProfileView.as_view()),
    path("api/v1/login/", views.sign_in),
    path("api/v1/logout/", views.sign_out),
    path("api/v1/register/", views.register),
    path("api/v1/initialize-super-admin/", views.initialize_super_admin),
    path("api/v1/verify/", views.verify_email),
    path("api/v1/verification-email/", views.request_link, {"operation": "verify"}),
    path("api/v1/recovery-email/", views.request_link, {"operation": "reset"}),
    path("api/v1/reset/", views.reset_password),
    path("api/v1/change-password/", views.change_password),
    path("api/v1/reports/operations/", OperationsReport.as_view()),
    path("api/v1/notices/", NoticeList.as_view()),
    path("api/v1/notices/<int:pk>/read/", NoticeRead.as_view()),
    path("api/v1/notices/read-all/", NoticeReadAll.as_view()),
    path("api/v1/notices/summary/", NoticeSummary.as_view()),
    path("api/v1/queues/<str:queue>/", CaseworkInbox.as_view()),
    path("api/v1/approvals/", ApprovalInbox.as_view()),
    path("api/v1/settings/system-health/", SystemHealth.as_view()),
    path("api/v1/schema/", SpectacularAPIView.as_view()),
    path("api/v1/", include(router.urls)),
]
