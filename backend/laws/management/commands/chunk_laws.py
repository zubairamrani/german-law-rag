import re
import xml.etree.ElementTree as ET

from django.core.management.base import BaseCommand
from django.db import transaction

from laws.models import Chunk, Law

MAX_CHUNK_CHARS = 1500  # rough stand-in for the embedding model's 512-token limit


SKIP_SECTIONS = {"Inhaltsübersicht", "Eingangsformel"}

# "(2) Die Kündigung ..." -> "2", "(1a) ..." -> "1a"; deliberately not "(weggefallen)"
ABSATZ_RE = re.compile(r"^\((\d+[a-z]?)\)\s*")

# Repealed norms contain only a placeholder like "-" or "(weggefallen)"
REPEALED_RE = re.compile(r"^[\s\-–]*(\(?(weggefallen|aufgehoben)\)?)?[\s\-–]*$")


def element_text(el):
    """All text inside el, including nested lists (<DL>/<DD>), with whitespace normalized."""
    return re.sub(r"\s+", " ", " ".join(el.itertext())).strip()


def norm_to_chunks(norm):
    """Turn one <norm> element into a list of dicts with keys section, title, absatz, content.

    Return [] for norms that should not become chunks.
    """
    section = norm.findtext("metadaten/enbez")
    if not section or section in SKIP_SECTIONS:
        return []  # structure headings ("Erster Abschnitt"), the law's own metadata, TOC

    titel = norm.find("metadaten/titel")
    title = element_text(titel) if titel is not None else ""

    paragraphs = [element_text(p) for p in norm.findall("textdaten/text/Content/P")]
    paragraphs = [p for p in paragraphs if p]
    content = "\n".join(paragraphs)
    if REPEALED_RE.match(content):
        return []

    base = {"section": section, "title": title}

    # Most § fit in one chunk: keep them whole so the Absätze keep their shared context.
    if len(content) <= MAX_CHUNK_CHARS:
        return [{**base, "absatz": "", "content": content}]

    # Long §: one chunk per Absatz.
    chunks = []
    for p in paragraphs:
        match = ABSATZ_RE.match(p)
        if REPEALED_RE.match(p[match.end():] if match else p):
            continue  # e.g. "(3) (weggefallen)"
        chunks.append({**base, "absatz": match.group(1) if match else "", "content": p})
    return chunks


class Command(BaseCommand):
    help = "Split each law's raw XML into chunks (one per §, or per Absatz for long §)."

    def add_arguments(self, parser):
        parser.add_argument("slugs", nargs="*", help="Laws to chunk; all if omitted.")

    def handle(self, *args, slugs, **options):
        # Only public laws have XML; client documents are chunked by load_demo_matters.
        laws = Law.objects.filter(matter__isnull=True)
        if slugs:
            laws = laws.filter(slug__in=slugs)

        for law in laws:
            chunks = []
            for norm in ET.fromstring(law.raw_xml).iter("norm"):
                for data in norm_to_chunks(norm):
                    chunks.append(Chunk(law=law, pos=len(chunks), **data))

            # Re-running replaces this law's chunks instead of duplicating them.
            with transaction.atomic():
                law.chunks.all().delete()
                Chunk.objects.bulk_create(chunks)

            self.stdout.write(f"{law.abbreviation}: {len(chunks)} chunks")
