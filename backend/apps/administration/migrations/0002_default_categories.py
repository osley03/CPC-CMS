from django.db import migrations


def load_categories(apps, schema_editor):
    category = apps.get_model("administration", "Category")
    for name in (
        "Product quality", "Product safety", "Pricing", "Refunds and returns",
        "Food safety", "Financial services", "Telecommunications", "E-commerce",
        "Misleading advertising", "Unfair contracts", "Service delivery", "Warranties",
        "Unfair trade practices", "Other complaints",
    ):
        category.objects.using(schema_editor.connection.alias).get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("administration", "0001_initial")]
    operations = [migrations.RunPython(load_categories, migrations.RunPython.noop)]
