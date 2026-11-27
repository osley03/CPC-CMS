from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import ConsumerProfile, Province, Role
from apps.administration.models import Category
from .models import Draft
from .services import submit


class DraftForm(serializers.Serializer):
    contact_email = serializers.EmailField(max_length=150)
    contact_phone = serializers.RegexField(r"^\+263[0-9]{8,9}$", required=False, allow_blank=True)
    preferred_contact = serializers.ChoiceField(choices=("email", "phone"))
    supplier = serializers.CharField(max_length=200)
    trading_name = serializers.CharField(max_length=200, allow_blank=True, required=False)
    branch = serializers.CharField(max_length=200, allow_blank=True, required=False)
    industry = serializers.CharField(max_length=100, allow_blank=True, required=False)
    supplier_address = serializers.CharField(max_length=400, allow_blank=True, required=False)
    supplier_email = serializers.EmailField(allow_blank=True, required=False)
    supplier_phone = serializers.CharField(max_length=30, allow_blank=True, required=False)
    supplier_website = serializers.URLField(allow_blank=True, required=False)
    province = serializers.ChoiceField(choices=Province.choices)
    district = serializers.CharField(max_length=100, allow_blank=True, required=False)
    category = serializers.CharField(max_length=100)
    subcategory = serializers.CharField(max_length=100, allow_blank=True, required=False)
    subject = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=12000)
    incident_date = serializers.DateField(required=False, allow_null=True)
    transaction_date = serializers.DateField(required=False, allow_null=True)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0, required=False, allow_null=True)
    currency = serializers.ChoiceField(choices=("USD", "ZWG", "ZAR"), required=False, allow_blank=True)
    product = serializers.CharField(max_length=180, allow_blank=True, required=False)
    receipt_reference = serializers.CharField(max_length=180, allow_blank=True, required=False)
    location = serializers.CharField(max_length=180, allow_blank=True, required=False)
    contacted_supplier = serializers.BooleanField()
    previous_contact_date = serializers.DateField(required=False, allow_null=True)
    supplier_response = serializers.CharField(max_length=4000, allow_blank=True, required=False)
    prior_actions = serializers.CharField(max_length=4000, allow_blank=True, required=False)
    remedy_type = serializers.ChoiceField(choices=("refund", "replacement", "repair", "compensation", "cancellation", "corrective_action", "other"))
    requested_remedy = serializers.CharField(max_length=4000)
    privacy_acknowledged = serializers.BooleanField()
    accuracy_declared = serializers.BooleanField()

    def validate(self, attrs):
        if self.partial:
            return attrs
        if not Category.objects.filter(name=attrs["category"], active=True).exists():
            raise ValidationError({"category": "Choose an active complaint category."})
        if not (attrs["privacy_acknowledged"] and attrs["accuracy_declared"]):
            raise ValidationError("Acknowledge the privacy notice and declaration before submitting.")
        if attrs["preferred_contact"] == "phone" and not attrs.get("contact_phone"):
            raise ValidationError({"contact_phone": "Enter a Zimbabwe telephone number in international format."})
        if attrs.get("amount") is not None and not attrs.get("currency"):
            raise ValidationError({"currency": "Select the transaction currency."})
        return attrs


class DraftActions:
    def require_consumer(self):
        if not self.request.user.grants.filter(role=Role.CONSUMER).exists():
            raise PermissionDenied()

    @action(detail=False, methods=["get", "post"])
    def draft(self, request):
        self.require_consumer()
        if request.method == "GET":
            draft = Draft.objects.filter(consumer=request.user, complaint__isnull=True).first()
            if draft:
                return Response({"id": draft.pk, "values": draft.values})
            profile = ConsumerProfile.objects.filter(user=request.user).first() or ConsumerProfile(user=request.user)
            return Response({"id": None, "values": {
                "contact_email": request.user.email, "contact_phone": profile.telephone,
                "preferred_contact": profile.preferred_contact, "province": profile.province, "district": profile.district,
            }})
        data = DraftForm(data=request.data, partial=True)
        data.is_valid(raise_exception=True)
        values = {
            key: data.fields[key].to_representation(value) if value is not None else None
            for key, value in data.validated_data.items()
        }
        draft, _ = Draft.objects.update_or_create(consumer=request.user, complaint__isnull=True, defaults={"values": values})
        return Response({"id": draft.pk, "values": draft.values})

    @action(detail=False, methods=["post"], url_path="submit-draft")
    def submit_draft(self, request):
        self.require_consumer()
        identifier = serializers.UUIDField().run_validation(request.data.get("id"))
        with transaction.atomic():
            draft = get_object_or_404(Draft.objects.select_for_update(), consumer=request.user, pk=identifier)
            if draft.complaint_id:
                return Response({"reference": draft.complaint.reference})
            data = DraftForm(data=draft.values)
            data.is_valid(raise_exception=True)
            values = dict(data.data)
            core = {key: values.pop(key) for key in ("province", "supplier", "subject", "description", "requested_remedy")}
            complaint = submit(request.user, {**core, "submission_details": values})
            draft.evidence.update(complaint=complaint, draft=None)
            draft.complaint = complaint
            draft.save(update_fields=["complaint"])
        return Response({"reference": complaint.reference}, status=201)
