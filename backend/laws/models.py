from django.db import models


class Law(models.Model):
    """One law as downloaded from gesetze-im-internet.de, kept raw for chunking later."""

    slug = models.CharField(max_length=50, unique=True)  # URL part, e.g. "bgb"
    abbreviation = models.CharField(max_length=50)  # <jurabk>, e.g. "BGB"
    title = models.TextField()  # <langue>, e.g. "Bürgerliches Gesetzbuch"
    source_url = models.URLField()
    raw_xml = models.TextField()
    fetched_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.abbreviation
