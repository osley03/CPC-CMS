from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.generics import ListAPIView, get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.complaints.services import visible_to
from .models import Notice


class NoticeSerializer(serializers.ModelSerializer):
    reference = serializers.UUIDField(source="complaint.reference")

    class Meta:
        model = Notice
        fields = ("id", "reference", "subject", "created_at", "read_at")


def available(request):
    return Notice.objects.filter(recipient=request.user, complaint__in=visible_to(request.user))


class NoticeList(ListAPIView):
    serializer_class = NoticeSerializer

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Notice.objects.none()
        return available(self.request).select_related("complaint")


class NoticeRead(APIView):
    def post(self, request, pk):
        notice = get_object_or_404(available(request), pk=pk)
        available(request).filter(pk=notice.pk, read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)


class NoticeReadAll(APIView):
    def post(self, request):
        if not request.user.is_authenticated:
            return Response(status=401)
        available(request).filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)


class NoticeSummary(APIView):
    """A small, permission-scoped count for navigation indicators."""

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"unread": 0})
        return Response({"unread": available(request).filter(read_at__isnull=True).count()})
