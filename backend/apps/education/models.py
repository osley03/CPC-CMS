from django.conf import settings
from django.db import models


class Article(models.Model):
    class Category(models.TextChoices):
        RIGHTS = "rights", "Consumer rights"
        GUIDE = "guide", "Complaint guide"
        FAQ = "faq", "Frequently asked questions"
        ALERT = "alert", "Consumer alerts"
        ABOUT = "about", "About the platform"
        ASSISTANCE = "assistance", "Contact and assistance"
        PRIVACY = "privacy", "Privacy policy"
        TERMS = "terms", "Terms of use"
        ACCESSIBILITY = "accessibility", "Accessibility statement"

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        SHONA = "sn", "Shona"
        NDEBELE = "nd", "Ndebele"

    slug = models.SlugField(max_length=120)
    category = models.CharField(max_length=24, choices=Category.choices)
    language = models.CharField(max_length=4, choices=Language.choices, default=Language.ENGLISH)
    title = models.CharField(max_length=220)
    content = models.TextField()
    published_at = models.DateTimeField(null=True)
    modified_at = models.DateTimeField(auto_now=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        ordering = ("-modified_at", "-pk")
        constraints = [models.UniqueConstraint(fields=["slug", "language"], name="unique_article_slug_language")]


class PublicationEvent(models.Model):
    article = models.ForeignKey(Article, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)
