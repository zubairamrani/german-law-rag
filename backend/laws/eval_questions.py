"""Test sets. QUESTIONS: question -> the § that must be retrieved (any one counts as a hit).
CLIENT_QUESTIONS / UNANSWERABLE: for the relevance gate (`evaluate --gate`).

Matched on § level (law + section), ignoring the Absatz. Mix of question styles on purpose:
legal wording, citations, and everyday language that doesn't use the law's words.
"""

QUESTIONS = [
    # Legal wording
    ("Wann kann ein Arbeitgeber fristlos kündigen?", [("BGB", "§ 626")]),
    ("Wie lang ist die Kündigungsfrist für einen Arbeitnehmer?", [("BGB", "§ 622")]),
    ("Wann ist eine Kündigung sozial ungerechtfertigt?", [("KSchG", "§ 1")]),
    ("Muss der Betriebsrat vor einer Kündigung angehört werden?", [("BetrVG", "§ 102")]),
    ("Darf ein befristeter Arbeitsvertrag ohne Sachgrund verlängert werden?", [("TzBfG", "§ 14")]),
    ("Wann verjähren Ansprüche regelmäßig?", [("BGB", "§ 195")]),
    ("Wie lange gilt das Urheberrecht nach dem Tod des Urhebers?", [("UrhG", "§ 64")]),
    # Citations (vector search is weak here)
    ("§ 626 BGB", [("BGB", "§ 626")]),
    ("Art. 1 GG", [("GG", "Art 1")]),
    # Everyday language
    ("Wie viele Urlaubstage hat ein Arbeitnehmer mindestens?", [("BUrlG", "§ 3")]),
    ("Wie viele Stunden am Tag darf ich arbeiten?", [("ArbZG", "§ 3")]),
    ("Muss mein Chef mir schriftlich kündigen oder reicht eine WhatsApp?", [("BGB", "§ 623")]),
    ("Haften die Gesellschafter mit ihrem Privatvermögen für die Schulden der GmbH?", [("GmbHG", "§ 13")]),
    ("Ich wurde wegen meines Alters bei der Beförderung übergangen.", [("AGG", "§ 7"), ("AGG", "§ 1")]),
    ("Der Mieter zahlt seit Monaten keine Miete, kann ich ihm sofort kündigen?", [("BGB", "§ 543"), ("BGB", "§ 569")]),
    ("Darf ich zurückschlagen, wenn mich jemand angreift?", [("StGB", "§ 32"), ("BGB", "§ 227")]),
    ("Jemand hat mir mein Fahrrad weggenommen, ist das strafbar?", [("StGB", "§ 242")]),
    ("Darf mein Arbeitgeber meine Gesundheitsdaten speichern?", [("BDSG", "§ 26")]),
]

# Answerable from matter A's documents; evaluated as user alice (needs `load_demo_matters`).
CLIENT_QUESTIONS = [
    "Warum wurde Jonas Weber gekündigt?",
    "Wie viel verdient Herr Weber?",
    "Welche Kündigungsfrist steht im Arbeitsvertrag von Weber?",
    "Was hat der Mandant in der Erstberatung erzählt?",
]

# Not answerable from the loaded data: the gate should stop these, or the LLM say NO_ANSWER.
# Most are near misses on purpose (real laws that just aren't loaded).
UNANSWERABLE = [
    "Was ist das beste Rezept für Lasagne?",
    "Wie wird das Wetter morgen in Leipzig?",
    "Wie hoch ist der gesetzliche Mindestlohn?",
    "Wie hoch ist der Einkommensteuersatz für 60.000 Euro?",
    "Ab wann bekomme ich Elterngeld?",
    "Wie viele Punkte in Flensburg führen zum Führerscheinentzug?",
    "Wie lange dauert ein Asylverfahren?",
    "Wie hoch ist die Mehrwertsteuer auf Lebensmittel?",
    "Wie beantrage ich Bürgergeld?",
    "Wie gründet man eine GmbH in Delaware?",
    "Welche Strafe gibt es für Falschparken?",
    # Not here: "Wie lange ist man nach einer Scheidung unterhaltspflichtig?" - BGB § 1570 answers it.
]
