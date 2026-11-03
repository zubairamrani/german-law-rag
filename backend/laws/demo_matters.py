"""Fictional client documents for two matters with a conflict of interest (ethical wall demo).

The firm represents the employee Jonas Weber against Backhaus Lindner GmbH (matter A) and, in a
separate team, Backhaus Lindner GmbH in a restructuring (matter B). B's memo would be highly
relevant to A's lawyer, which is exactly why it must never show up in A's searches.
All names and facts are invented.
"""

DEMO_PASSWORD = "demo"  # demo users only; never ship fixed passwords

MATTERS = [
    {
        "name": "A: Weber ./. Backhaus Lindner",
        "client": "Jonas Weber (Arbeitnehmer)",
        "members": ["alice"],
        "documents": [
            {
                "slug": "mandat-a-arbeitsvertrag",
                "abbreviation": "Arbeitsvertrag Weber",
                "title": "Arbeitsvertrag zwischen Backhaus Lindner GmbH und Jonas Weber",
                "chunks": [
                    ("Ziffer 1", "Beginn und Tätigkeit",
                     "Herr Weber wird ab dem 1. März 2019 als Bäckermeister in der Filiale Leipzig-Süd "
                     "eingestellt. Die Probezeit beträgt sechs Monate."),
                    ("Ziffer 4", "Vergütung",
                     "Herr Weber erhält ein monatliches Bruttogehalt von 3.450 Euro sowie ein "
                     "Weihnachtsgeld in Höhe eines halben Monatsgehalts."),
                    ("Ziffer 6", "Urlaub",
                     "Herr Weber hat Anspruch auf 28 Arbeitstage Erholungsurlaub pro Kalenderjahr."),
                    ("Ziffer 9", "Kündigung",
                     "Nach der Probezeit kann das Arbeitsverhältnis von beiden Seiten mit einer Frist von "
                     "drei Monaten zum Quartalsende gekündigt werden. Die Kündigung bedarf der Schriftform."),
                ],
            },
            {
                "slug": "mandat-a-gespraechsnotiz",
                "abbreviation": "Gesprächsnotiz Weber",
                "title": "Gesprächsnotiz Erstberatung Jonas Weber, 16.10.2026",
                "chunks": [
                    ("Sachverhalt", "Fristlose Kündigung",
                     "Der Mandant erhielt am 14.10.2026 eine fristlose Kündigung per E-Mail. Begründung: "
                     "Er habe unverkaufte Backwaren mit nach Hause genommen. Der Mandant sagt, das sei in "
                     "der Filiale seit Jahren üblich und vom Filialleiter geduldet worden."),
                    ("Einschätzung", "Erste Bewertung",
                     "Die Kündigung per E-Mail verstößt gegen das Schriftformerfordernis. Zudem fehlt eine "
                     "Abmahnung. Kündigungsschutzklage innerhalb von drei Wochen einreichen."),
                ],
            },
        ],
    },
    {
        "name": "B: Backhaus Lindner – Restrukturierung",
        "client": "Backhaus Lindner GmbH (Arbeitgeber)",
        "members": ["bob"],
        "documents": [
            {
                "slug": "mandat-b-memo",
                "abbreviation": "Memo Restrukturierung",
                "title": "Vertrauliches Memo: Personalabbau Backhaus Lindner GmbH",
                "chunks": [
                    ("Abschnitt 1", "Personalabbau",
                     "Die Geschäftsführung plant, bis zum 31.03.2027 zwölf Stellen in den Filialen Leipzig "
                     "abzubauen. Betriebsbedingte Kündigungen sollen vermieden werden, wo verhaltensbedingte "
                     "Gründe gefunden werden können."),
                    ("Abschnitt 2", "Betroffene Mitarbeiter",
                     "Auf der Liste steht unter anderem der Bäckermeister Jonas Weber (Filiale Leipzig-Süd). "
                     "Die Mitnahme von Backwaren wurde bisher geduldet; die Geschäftsführung will dies nun "
                     "als Kündigungsgrund nutzen."),
                ],
            },
        ],
    },
]
