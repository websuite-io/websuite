from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Die geteilte Basis liegt in der Plattform, nicht hier. `Owned` ist abstrakt,
# der Umzug hat deshalb keine Migration gekostet - die Felder stehen weiter in
# den Tabellen dieses Moduls.
#
# `SectionOwnedQuerySet` stand hier daneben und wurde von keinem Modell benutzt;
# was es ausdruecken wollte - Besitz ueber eine Relation - kann `Table.owned_via`
# in `tables.py` schon.
from core.backend.database.models import Owned


class Script(Owned):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    mastery_achieved = models.BooleanField(default=False)
    master_practice_completed = models.BooleanField(default=False)

    # JSON rather than a Postgres array: it is the same data on SQLite and
    # Postgres, and at this size no index is missing.
    tags = models.JSONField(default=list, blank=True)

    # Entry node of the tree. Null means "the lowest section_order".
    root_section = models.ForeignKey(
        "ScriptSection",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    default_grading = models.CharField(max_length=8, default="verbatim")
    # How far the chain has been recited in one go, counted in passages.
    chain_progress = models.PositiveIntegerField(default=0)

    # Whether passages of this script carry notes. On while a script is being
    # written, off once it is settled: a note button on a script that is done
    # being changed is one more thing in the way during practice.
    notes_enabled = models.BooleanField(default=True)

    # Which round of the script the passages currently show - "1.2-beta". The
    # number is written in the Word title, which is where it is maintained, so
    # it is read from there on import rather than counted up here.
    current_version = models.CharField(max_length=40, blank=True, default="")

    # Telefon- oder Videoskript. Ein Feld und keine Tags: Tags sind freier Text
    # des Nutzers, die Sorte steuert Verhalten - ein Videoskript braucht keine
    # Kette, und die Anrufansicht des CRM bietet nur Telefonskripte an.
    PHONE = "phone"
    VIDEO = "video"
    KINDS = [(PHONE, "Telefon"), (VIDEO, "Video")]
    kind = models.CharField(max_length=8, choices=KINDS, default=PHONE)

    # Archiviert statt geloescht (1.0): aus der Liste und der faelligen Uebung heraus, mit Lernstand,
    # Fassungen und Aufnahmen - und mit einem Klick zurueck.
    archived = models.BooleanField(default=False)

    # Eine eigene Vorlage (1.0): ein Skript, aus dem neue entstehen. Sie steht unter „Aus Vorlage“
    # und nicht in der Liste und wird nicht geuebt.
    is_template = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class ScriptLearning(Owned):
    """
    Wie weit ein Konto mit einem ganzen Skript ist (1.0) - die Kette, gemeistert, Meisterpruefung.

    Stand bis 1.0 am Skript selbst (`chain_progress`, `mastery_achieved`, `master_practice_completed`).
    Mit dem Teilen lernt jedes Konto dasselbe Skript selbst, also gehoert der Stand ans Konto - wie der
    Lernstand je Abschnitt. Die Spalten am Skript bleiben fuer alte Sicherungen und werden nicht mehr
    geschrieben.
    """

    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="learning")
    chain_progress = models.PositiveIntegerField(default=0)
    mastery_achieved = models.BooleanField(default=False)
    master_practice_completed = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "script"], name="one_learning_row_per_script")
        ]


class ScriptSection(Owned):
    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="sections")
    section_text = models.TextField(blank=True, default="")
    section_order = models.PositiveIntegerField()

    # What the passage is called. A branching script cannot be read without
    # names: several answers lead into the same passage, so its position in
    # the list says nothing about what it is.
    title = models.CharField(max_length=200, blank=True, default="")

    # What the passage is meant to achieve. Unlike the title, which names it,
    # this says why it is said at all - and it is the retrieval cue once the
    # words themselves are hidden.
    goal = models.CharField(max_length=300, blank=True, default="")

    # Word for word, or by meaning. Per passage, not per script: an opening is
    # built to land in a particular order, a needs question recited verbatim
    # only sounds recited.
    grading = models.CharField(max_length=8, default="verbatim")
    key_words = models.JSONField(default=list, blank=True)

    # Prompts for practice, uncovered one at a time when it will not come.
    # Deliberately not `key_words`: those are the criterion a paraphrase is
    # graded against, so showing them as help would make every hint a
    # requirement - the opposite of what is meant here.
    #
    # The order is content, not presentation: they are uncovered top down, so
    # what helps first goes first.
    key_points = models.JSONField(default=list, blank=True)

    # What the author wants to change about this passage. Written during
    # practice, where it occurs to them; read in the editor, where it gets
    # done. Never spoken, never graded.
    note = models.TextField(blank=True, default="")

    # A handover into another script. Such a passage has no text of its own:
    # reaching it ends the run and offers the next script.
    links_to_script = models.ForeignKey(
        Script, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    # Was es fuer einen Anruf bedeutet, hier anzukommen - "appointment" fuer
    # einen Abschnitt "Termin vereinbart". Ein freier Schluessel, keine Wahl aus
    # einer Liste des CRM: dieses Modul kennt das CRM nicht. Die Schluessel, die
    # der Editor anbietet, stehen in `frontend/lib/outcomes.ts`; das CRM ordnet
    # sie seinen Status zu. Leer heisst: bedeutet nichts.
    outcome = models.CharField(max_length=40, blank=True, default="")

    # Where the node sits on the tree canvas; null until it has been placed.
    pos_x = models.FloatField(null=True, blank=True)
    pos_y = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["section_order"]

    def __str__(self):
        return self.title or f"Abschnitt {self.section_order}"


class ScriptBranch(Owned):
    """An answer the other side can give, and where it leads."""

    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="branches")
    from_section = models.ForeignKey(
        ScriptSection, on_delete=models.CASCADE, related_name="outgoing"
    )
    to_section = models.ForeignKey(
        ScriptSection, on_delete=models.CASCADE, related_name="incoming"
    )
    label = models.CharField(max_length=200)
    position = models.PositiveIntegerField(default=0)

    # Which side of the box the arrow leaves and enters. Purely how it is
    # drawn; the branch means the same whichever side it hangs on.
    from_handle = models.CharField(max_length=10, blank=True, default="")
    to_handle = models.CharField(max_length=10, blank=True, default="")

    # Was diese Antwort fuer den Anruf bedeutet - "not_interested" fuer
    # "Kein Interesse". Wie `ScriptSection.outcome` ein freier Schluessel.
    outcome = models.CharField(max_length=40, blank=True, default="")

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return self.label


class ScriptVersion(Owned):
    """
    One round of a script, with the Word file it came from.

    These scripts are not written in the app. They are written in Word and
    imported again after every round of calls, and the previous wording has to
    stay readable - it is sometimes the better one. The snapshot is what makes
    this more than a filing cabinet: the passages and answers as they stood,
    so an older round can be looked at and restored without going back through
    Word.
    """

    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="versions")
    version = models.CharField(max_length=40)
    note = models.TextField(blank=True, default="")

    # The stored original, by the path the browser chose - see ScriptFile.
    file_path = models.CharField(max_length=300, blank=True, default="")
    file_name = models.CharField(max_length=255, blank=True, default="")

    snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["script", "version"], name="one_row_per_script_version"
            )
        ]

    def __str__(self):
        return f"{self.script.title} {self.version}"


class ScriptFile(Owned):
    """
    A file that belongs to a script rather than to a passage - so far only the
    Word original of an imported version.

    Separate from `Recording` because a take is always about one passage and
    this is not: the .docx is the whole script, and forcing it into the
    recording table would mean a passage it does not have.
    """

    bucket = models.CharField(max_length=40, default="script-files")
    # The key the browser stored it under, `<scriptId>/<versionId>.docx`. It is
    # what `ScriptVersion.file_path` points at and what a download asks for.
    path = models.CharField(max_length=300)
    file = models.FileField(upload_to="script-files/%Y/%m/")
    file_size = models.PositiveBigIntegerField(default=0)
    mime_type = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "path"], name="one_file_per_path")
        ]

    def __str__(self):
        return self.path


class ScriptOpenAnswer(Owned):
    """An answer no branch covered, noted during a run."""

    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="open_answers")
    from_section = models.ForeignKey(
        ScriptSection, on_delete=models.CASCADE, related_name="open_answers"
    )
    answer_text = models.TextField()
    continued_to_section = models.ForeignKey(
        ScriptSection, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]


class LearningProgress(Owned):
    """
    How well one passage sits, and when it is worth practising again.

    Typed and spoken are kept apart because they are different skills: being
    able to write a passage says little about being able to say it under
    pressure, and saying it is the point.
    """

    # Ein Fremdschluessel, keine 1:1-Beziehung (1.0): ein geteiltes Skript lernt jedes Konto selbst,
    # also hat ein Abschnitt eine Zeile je Konto - `one_progress_row_per_passage` haelt das eindeutig.
    section = models.ForeignKey(
        ScriptSection, on_delete=models.CASCADE, related_name="progress"
    )

    reliability_score = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(15)]
    )
    speech_score = models.FloatField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(15)]
    )

    # Clean runs in a row, reset by any mistake. The cue level moves on two,
    # not on one - a single lucky run is not a threshold.
    clean_streak = models.PositiveIntegerField(default=0)
    # How much of the text is still shown, 1-5. Stored rather than derived,
    # because it may only rise once the criterion is met and falls after a slip.
    cue_level = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    last_practiced = models.DateTimeField(null=True, blank=True)
    # When the passage is due again. Null means "now".
    due_at = models.DateTimeField(null=True, blank=True)
    # The rung of the interval ladder, in minutes.
    interval_min = models.PositiveIntegerField(default=0)
    lapses = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "section"], name="one_progress_row_per_passage"
            )
        ]
        verbose_name_plural = "learning progress"


class PracticeAttempt(Owned):
    """
    Every check, right or wrong.

    Only flawless runs used to be logged, which made this table useless for
    the one question it can answer: which words keep going wrong.
    """

    TYPED = "typed"
    SPOKEN = "spoken"
    CHANNELS = [(TYPED, "getippt"), (SPOKEN, "gesprochen")]

    section = models.ForeignKey(
        ScriptSection, on_delete=models.CASCADE, related_name="attempts"
    )
    # The cue level the run was made at, 1-5.
    mode = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    channel = models.CharField(max_length=6, choices=CHANNELS, default=TYPED)
    error_count = models.PositiveIntegerField(default=0)
    typed_text = models.TextField(blank=True, default="")
    completed_at = models.DateTimeField(auto_now_add=True)
    # Die Fassung, gegen die geuebt wurde - nicht die, die heute gilt.
    # `current_version` am Skript wandert mit jedem Import weiter; ohne diese
    # Spalte saehe jeder alte Versuch rueckwirkend nach der neuesten Runde aus.
    # NULL fuer alles, was vor dieser Spalte entstanden ist: unbekannt ist die
    # Wahrheit, und eine geratene Fassung waere schlimmer als keine. Leer heisst
    # dagegen: das Skript hatte damals keine Fassungsnummer.
    script_version = models.CharField(max_length=40, null=True, blank=True, default=None)

    class Meta:
        ordering = ["-completed_at"]


# `UserSettings` ist in die Plattform gezogen (`core.models`). Die vier
# Plattformspalten - Design, Zeitstempel, Helligkeit, Akzent - gehoeren allen
# Modulen; haetten sie hier gelegen, haette das Deinstallieren dieses Moduls das
# Design des Benutzers mitgenommen.
#
# Die sechs fachlichen Spalten (vier Punktabzuege, `speech_engine`,
# `whisper_model`) liegen jetzt in `core.ModuleSettings` unter dem Schluessel
# "scripts". Damit faellt auch `SPEECH_ENGINES` als `choices=` weg: in einem
# freien JSON kann Django nichts erzwingen, also prueft es die Seite - siehe
# `utils/settingsDraft.ts`, wo `oneOf()` genau das schon tut.


# `AiProviderSettings` stand hier bis 0.7: ein Modell fuer einen KI-Anbieter mit
# dem Schluessel im Klartext. Kein Code rief je einen solchen Dienst auf, und ein
# totes Geheimnisfeld wartet nur auf den ersten, der es in gutem Glauben fuellt -
# dann liegt der Schluessel in der Datenbank und in jeder Kopie davon. Geloescht
# statt abgesichert (Sicherheit, Posten 8). Kommt die Faehigkeit spaeter, kommt sie
# mit einem Entwurf fuer Geheimnisse, nicht mit einem Textfeld.


class Recording(Owned):
    """
    A take, audio or video.

    The file goes to MEDIA_ROOT and is handed out by a view that checks
    ownership first - never by a public URL.
    """

    AUDIO = "audio"
    VIDEO = "video"
    KINDS = [(AUDIO, "Audio"), (VIDEO, "Video")]

    #: Nullable, weil der Upload in zwei Schritten passiert.
    #:
    #: `media.py:upload` legt die Zeile an, sobald die Datei da ist - zu diesem
    #: Zeitpunkt kennt der Server den Abschnitt moeglicherweise noch nicht.
    #: Erst der zweite Schritt traegt die Metadaten nach und findet die Zeile
    #: ueber `upsert_on="storage_path"` wieder (`core/db_api.py:existing_row`).
    #:
    #: Ohne `null=True` scheiterte **jedes** Speichern einer Aufnahme mit einem
    #: IntegrityError, Audio wie Video, und der Benutzer sah nur „Fehler beim
    #: Hochladen der Aufnahme". Der Test schickte `section_id` von Hand mit und
    #: deckte den Weg der Anwendung deshalb nicht ab.
    #:
    #: Der normale Weg sendet den Abschnitt trotzdem gleich im ersten Schritt -
    #: Guertel und Hose. Eine Zeile ohne Abschnitt waere in der Oberflaeche
    #: unsichtbar, weil `RecordingsList` nach `section_id` filtert;
    #: `test_media.py` haelt das fest.
    section = models.ForeignKey(
        ScriptSection,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="recordings",
    )
    practice_attempt = models.ForeignKey(
        PracticeAttempt, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=5, choices=KINDS)
    file = models.FileField(upload_to="recordings/%Y/%m/")
    duration = models.FloatField(default=0)
    file_size = models.PositiveBigIntegerField(default=0)
    mime_type = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]


class DeliveryRun(Owned):
    """One spoken run through a script, as the five delivery rules measured it."""

    script = models.ForeignKey(
        Script, on_delete=models.CASCADE, related_name="delivery_runs"
    )
    metrics = models.JSONField(default=dict)
    # Die Fassung, in der vorgetragen wurde - nicht die, die heute gilt.
    # `current_version` am Skript wandert mit jedem Import weiter; ohne diese
    # Spalte saehe jeder alte Vortragslauf rueckwirkend nach der neuesten Runde aus.
    # NULL fuer alles, was vor dieser Spalte entstanden ist: unbekannt ist die
    # Wahrheit, und eine geratene Fassung waere schlimmer als keine. Leer heisst
    # dagegen: das Skript hatte damals keine Fassungsnummer.
    script_version = models.CharField(max_length=40, null=True, blank=True, default=None)

    class Meta:
        ordering = ["-created_at"]


class ScriptRun(Owned):
    """
    Ein Durchgang durch das ganze Skript, vom ersten bis zum letzten Abschnitt.

    Das Ziel ist, ein Skript hundertmal durchzugehen - getippt, gesprochen oder als
    Kette, mit oder ohne Fehler. Der Zaehler ist die Anzahl dieser Zeilen und keine
    Zahl am Skript: zwei Uebungen, die zugleich enden, koennten eine Zahl einander
    ueberschreiben, eine Zeile je Durchgang nicht. Und die Historie bekommt damit,
    wann welches Skript wie durchgegangen wurde.
    """

    TYPED = "typed"
    SPOKEN = "spoken"
    CHAIN = "chain"
    TALK = "talk"
    CHANNELS = [(TYPED, "getippt"), (SPOKEN, "gesprochen"), (CHAIN, "Kette"), (TALK, "Gespräch")]

    script = models.ForeignKey(Script, on_delete=models.CASCADE, related_name="runs")
    channel = models.CharField(max_length=6, choices=CHANNELS)
    # Wie an `PracticeAttempt`: die Fassung von damals, nicht die von heute.
    script_version = models.CharField(max_length=40, null=True, blank=True, default=None)
    # Welcher Weg durch den Baum gegangen wurde - die Kennungen der Antworten,
    # mit ">" verbunden. Nur die Gespraechsuebung setzt ihn; aus ihm liest sie,
    # welche Varianten schon geuebt sind. Leer heisst: ohne Variante gezaehlt.
    variant = models.TextField(blank=True, default="")
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-completed_at"]

