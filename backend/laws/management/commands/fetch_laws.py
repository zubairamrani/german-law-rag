import io
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

from django.core.management.base import BaseCommand

from laws.models import Law

BASE_URL = "https://www.gesetze-im-internet.de/{slug}/xml.zip"

# Slugs are the URL path on gesetze-im-internet.de (not always the abbreviation, e.g. uwg_2004).
DEFAULT_SLUGS = [
    "bgb", "hgb", "gg", "stgb", "zpo",
    "kschg", "betrvg", "agg", "tzbfg", "burlg", "arbzg",
    "gmbhg", "bdsg_2018", "uwg_2004", "urhg",
]


class Command(BaseCommand):
    help = "Download laws as XML from gesetze-im-internet.de and store the raw text."

    def add_arguments(self, parser):
        parser.add_argument("slugs", nargs="*", default=DEFAULT_SLUGS)

    def handle(self, *args, slugs, **options):
        for slug in slugs:
            url = BASE_URL.format(slug=slug)
            with urllib.request.urlopen(url, timeout=30) as resp:
                data = resp.read()

            # Each zip contains exactly one XML file; read it in memory, never extract to disk.
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                xml_name = next(n for n in zf.namelist() if n.endswith(".xml"))
                raw_xml = zf.read(xml_name).decode("utf-8")

            # The first <norm> holds the law's metadata.
            meta = ET.fromstring(raw_xml).find("norm/metadaten")
            law, created = Law.objects.update_or_create(
                slug=slug,
                defaults={
                    # <amtabk> is the official short form ("UWG"); <jurabk> may carry a year ("UWG 2004").
                    "abbreviation": meta.findtext("amtabk") or meta.findtext("jurabk"),
                    "title": meta.findtext("langue"),
                    "source_url": url,
                    "raw_xml": raw_xml,
                },
            )
            action = "created" if created else "updated"
            self.stdout.write(f"{action}: {law.abbreviation} – {law.title} ({len(raw_xml):,} chars)")
