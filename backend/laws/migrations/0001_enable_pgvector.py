from django.db import migrations
from pgvector.django import VectorExtension


class Migration(migrations.Migration):
    # Runs CREATE EXTENSION vector; must happen before any VectorField table exists.
    dependencies = []

    operations = [
        VectorExtension(),
    ]
