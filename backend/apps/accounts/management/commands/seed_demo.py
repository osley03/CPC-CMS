from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Grant, Province, Role, Verification
from apps.complaints.models import Complaint
from apps.complaints.services import submit
from apps.education.models import Article
from apps.partners.models import Membership, Organisation


class Command(BaseCommand):
    help = "Create fictional development accounts and one fictional complaint."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demonstration data can only be loaded in development.")
        users = {}
        for role in Role:
            email = f"{role.value}@demo.example"
            user, _ = get_user_model().objects.get_or_create(username=email, defaults={"email": email})
            user.set_password("Fictional-ICPCMS-2026!")
            user.save(update_fields=["password"])
            province = "" if role in {Role.CONSUMER, Role.ADMIN, Role.SUPER_ADMIN} else Province.HARARE
            grant_role = Role.ADMIN if role == Role.SUPER_ADMIN else role
            if role == Role.SUPER_ADMIN:
                Grant.objects.filter(user=user, role=Role.SUPER_ADMIN).delete()
            Grant.objects.get_or_create(user=user, role=grant_role, province=province)
            Verification.objects.update_or_create(user=user, defaults={"email": user.email})
            users[role] = user
        subject = "Fictional example: faulty desk lamp"
        if not Complaint.objects.filter(consumer=users[Role.CONSUMER], subject=subject).exists():
            submit(users[Role.CONSUMER], {
                "subject": subject, "supplier": "Fictional Sunrise Lighting",
                "province": Province.HARARE, "description": "The lamp stopped working after two uses.",
                "requested_remedy": "Replacement or refund.",
            })
        admin = users[Role.ADMIN]
        for role, name in [(Role.SUPPLIER, "Fictional Sunrise Lighting"), (Role.STAKEHOLDER, "Fictional Consumer Support Network")]:
            organisation, _ = Organisation.objects.get_or_create(
                kind=role, registry_number=f"DEMO-{role.value.upper()}",
                defaults={"name": name, "verified_at": timezone.now(), "verified_by": admin},
            )
            Membership.objects.get_or_create(
                user=users[role], organisation=organisation, defaults={"approved_by": admin},
            )
        Article.objects.get_or_create(slug="using-this-demonstration", language=Article.Language.ENGLISH, defaults={
            "category": Article.Category.ABOUT,
            "title": "Using the ICPCMS demonstration",
            "content": "This demonstration uses fictional organisations and complaint records. "
                       "Use the complaint reference to locate your record and follow its progress. "
                       "Please do not enter real personal information in this environment.",
            "author": admin,
            "published_at": timezone.now(),
        })
        self.stdout.write(self.style.SUCCESS("Fictional development accounts, organisations, content and complaint are available."))
