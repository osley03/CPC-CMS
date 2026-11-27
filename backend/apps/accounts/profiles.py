from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ConsumerProfile, Province, Role


class ProfileSerializer(serializers.ModelSerializer):
    telephone = serializers.RegexField(r"^\+263[0-9]{8,9}$", required=False, allow_blank=True)

    class Meta:
        model = ConsumerProfile
        fields = ("full_name", "telephone", "province", "district", "language", "preferred_contact", "workflow_email")

    def validate(self, attrs):
        if attrs.get("preferred_contact") == "phone" and not attrs.get("telephone"):
            raise serializers.ValidationError({"telephone": "Enter your Zimbabwe telephone number in international format."})
        return attrs


class ProfileView(APIView):
    def get(self, request):
        profile = ConsumerProfile.objects.filter(user=request.user).first() or ConsumerProfile(user=request.user)
        return Response({"email": request.user.email, **ProfileSerializer(profile).data})

    @transaction.atomic
    def post(self, request):
        if not request.user.grants.filter(role=Role.CONSUMER).exists():
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()
        data = ProfileSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile, _ = ConsumerProfile.objects.update_or_create(user=request.user, defaults=data.validated_data)
        return Response({"email": request.user.email, **ProfileSerializer(profile).data})
