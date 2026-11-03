from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from laws.demo_matters import DEMO_PASSWORD, MATTERS
from laws.embeddings import chunk_text, embed
from laws.models import Chunk, Law, Matter


class Command(BaseCommand):
    help = "Create the demo matters, users (password 'demo') and client documents, chunked and embedded."

    def handle(self, *args, **options):
        User = get_user_model()
        for data in MATTERS:
            with transaction.atomic():
                matter, _ = Matter.objects.update_or_create(name=data["name"], defaults={"client": data["client"]})
                for username in data["members"]:
                    user, created = User.objects.get_or_create(username=username)
                    if created:
                        user.set_password(DEMO_PASSWORD)
                        user.save()
                    matter.members.add(user)

                for doc in data["documents"]:
                    law, _ = Law.objects.update_or_create(
                        slug=doc["slug"],
                        defaults={"abbreviation": doc["abbreviation"], "title": doc["title"], "matter": matter},
                    )
                    # Every chunk carries the document's matter: this is what retrieval filters on.
                    chunks = [
                        Chunk(law=law, matter=matter, pos=pos, section=section, title=title, content=content)
                        for pos, (section, title, content) in enumerate(doc["chunks"])
                    ]
                    for chunk, vector in zip(chunks, embed([chunk_text(c) for c in chunks])):
                        chunk.embedding = vector
                    law.chunks.all().delete()
                    Chunk.objects.bulk_create(chunks)

            self.stdout.write(f"{matter}: members {data['members']}, {len(data['documents'])} documents")
