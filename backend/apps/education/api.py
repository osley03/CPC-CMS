from django.db import transaction
from django.utils import timezone
from rest_framework import filters, mixins, permissions, serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.access import has_administrator_permission
from .models import Article, PublicationEvent


class ContentManager(permissions.BasePermission):
    def has_permission(self, request, view):
        return (has_administrator_permission(request.user, "content") or
                request.user.is_authenticated and request.user.grants.filter(role=Role.SUPER_ADMIN).exists())


class ArticleSerializer(serializers.ModelSerializer):
    content = serializers.CharField(max_length=30000)

    class Meta:
        model = Article
        fields = ("id", "slug", "category", "language", "title", "content", "published_at", "modified_at")
        read_only_fields = ("published_at", "modified_at")


class PublicArticleViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Article.objects.filter(published_at__isnull=False)
    permission_classes = [permissions.AllowAny]
    serializer_class = ArticleSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ("title", "content")

    def get_queryset(self):
        query = super().get_queryset()
        category = self.request.query_params.get("category")
        language = self.request.query_params.get("language", Article.Language.ENGLISH)
        if language not in Article.Language.values or (category and category not in Article.Category.values):
            raise ValidationError("Select a supported category and language.")
        query = query.filter(language=language)
        if category:
            query = query.filter(category=category)
        return query


class EditorialViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin,
                       viewsets.GenericViewSet):
    queryset = Article.objects.all()
    permission_classes = [ContentManager]
    serializer_class = ArticleSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    @transaction.atomic
    def perform_create(self, serializer):
        article = serializer.save(author=self.request.user)
        PublicationEvent.objects.create(article=article, actor=self.request.user, operation="draft")

    @transaction.atomic
    def perform_update(self, serializer):
        article = Article.objects.select_for_update().get(pk=serializer.instance.pk)
        if article.published_at:
            raise ValidationError("Withdraw this article before editing it.")
        serializer.instance = article
        serializer.save()
        PublicationEvent.objects.create(article=article, actor=self.request.user, operation="edit")

    @transaction.atomic
    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        article = Article.objects.select_for_update().filter(pk=self.get_object().pk).get()
        if not article.published_at:
            article.published_at = timezone.now()
            article.save(update_fields=["published_at", "modified_at"])
            PublicationEvent.objects.create(article=article, actor=request.user, operation="publish")
        return Response(self.get_serializer(article).data)

    @transaction.atomic
    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        article = Article.objects.select_for_update().filter(pk=self.get_object().pk).get()
        if article.published_at:
            article.published_at = None
            article.save(update_fields=["published_at", "modified_at"])
            PublicationEvent.objects.create(article=article, actor=request.user, operation="withdraw")
        return Response(self.get_serializer(article).data)
