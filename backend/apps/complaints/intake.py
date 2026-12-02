from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.accounts.actions import verified
from apps.accounts.models import Province, Role
from .models import Complaint
from .services import submit


class AssistedInput(serializers.Serializer):
    consumer_email = serializers.EmailField(max_length=150)
    province = serializers.ChoiceField(choices=Province.choices)
    source = serializers.ChoiceField(choices=("walk_in", "telephone", "email"))
    supplier = serializers.CharField(max_length=200)
    subject = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=12000)
    requested_remedy = serializers.CharField(max_length=4000)
    consent_confirmed = serializers.BooleanField()

    def validate_consent_confirmed(self, value):
        if not value:
            raise serializers.ValidationError("Confirm the consumer authorised this submission.")
        return value


class IntakeActions:
    @action(detail=False, methods=["post"], url_path="assisted-intake")
    @transaction.atomic
    def assisted_intake(self, request):
        data = AssistedInput(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        province = values["province"]
        if not (request.user.grants.filter(role=Role.ADMIN).exists() or request.user.grants.filter(role=Role.INTAKE, province=province).exists()):
            raise PermissionDenied()
        email = values.pop("consumer_email").lower()
        consumer = get_user_model().objects.filter(username=email, is_active=True, grants__role=Role.CONSUMER).first()
        if consumer is None or not verified(consumer):
            raise serializers.ValidationError({"consumer_email": "The consumer must first register and verify their email."})
        source = values.pop("source")
        consent = values.pop("consent_confirmed")
        values.update(source=source, submission_details={"assisted_consent_confirmed": consent})
        record = submit(consumer, values, actor=request.user)
        return Response({"reference": record.reference}, status=201)
