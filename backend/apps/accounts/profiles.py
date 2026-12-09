from django.db import transaction
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ConsumerProfile, Province


class ProfileSerializer(serializers.ModelSerializer):
    telephone = serializers.RegexField(r"^\+263[0-9]{8,9}$", required=False, allow_blank=True)

    class Meta:
        model = ConsumerProfile
        fields = (
            "full_name", "national_id_number", "telephone", "province", "district", "language",
            "preferred_contact", "workflow_email",
        )
        read_only_fields = ("full_name", "national_id_number")

    def validate(self, attrs):
        if attrs.get("preferred_contact") == "phone" and not attrs.get("telephone"):
            raise serializers.ValidationError({"telephone": "Enter your Zimbabwe telephone number in international format."})
        return attrs


class ProfileView(APIView):
    @staticmethod
    def response_data(user, profile):
        return {
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            **ProfileSerializer(profile).data,
        }

    def get(self, request):
        profile = ConsumerProfile.objects.filter(user=request.user).first() or ConsumerProfile(user=request.user)
        return Response(self.response_data(request.user, profile))

    @transaction.atomic
    def post(self, request):
        data = ProfileSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        profile, _ = ConsumerProfile.objects.update_or_create(user=request.user, defaults=data.validated_data)
        return Response(self.response_data(request.user, profile))
