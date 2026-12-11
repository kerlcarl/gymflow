"""Fachliche Fehler des Business Layers.

Der Business Layer kennt kein HTTP. Er meldet Probleme mit diesen Exceptions;
erst der Service Layer übersetzt sie in HTTP-Statuscodes:

    NichtGefunden            -> 404 Not Found
    UngueltigeEingabe        -> 400 Bad Request
    GeschaeftsregelVerletzt  -> 409 Conflict (gilt für alle Unterklassen)

Unterschied 400 und 409:
- UngueltigeEingabe (400): der Wert ist an sich unmöglich, egal was in der
  DB steht (z. B. Dauer 45 Minuten, Trainer nicht in der Liste, Alter über 120).
- GeschaeftsregelVerletzt (409): der Wert verstösst gegen eine Geschäftsregel
  GR-1 bis GR-8, oft wegen des aktuellen Zustands (Kurs voll, E-Mail schon
  vergeben). Auch ZuJungError gehört dazu, weil das Mindestalter GR-5 ist.
Formatfehler (Feld fehlt, falscher Typ) prüft schon Pydantic: 422.

Jede Klasse hat einen festen `code` (z. B. "KURS_VOLL"), den das Frontend
auswerten kann. Die lesbare Meldung erhält man mit str(fehler).
"""


class NichtGefunden(Exception):
    """Ein angefragtes Objekt existiert nicht."""
    code = "NICHT_GEFUNDEN"


class UngueltigeEingabe(Exception):
    """Eingabewerte sind fachlich unmöglich (z. B. Dauer 0 Minuten)."""
    code = "UNGUELTIGE_EINGABE"


class GeschaeftsregelVerletzt(Exception):
    """Basisklasse für Verstösse gegen eine Geschäftsregel."""
    code = "GESCHAEFTSREGEL_VERLETZT"


# GR-1 Kapazität
class KursAusgebuchtError(GeschaeftsregelVerletzt):
    code = "KURS_VOLL"


# GR-2 Keine Doppelbuchung
class DoppelbuchungError(GeschaeftsregelVerletzt):
    code = "BEREITS_GEBUCHT"


# GR-3 Premium-Kurse
class NurPremiumError(GeschaeftsregelVerletzt):
    code = "NUR_PREMIUM"


# GR-3 gilt auch beim Ändern: Premium-Buchungen dürfen nicht nachträglich
# ungültig werden (Herabstufen des Mitglieds oder Kurs neu nur Premium)
class PremiumBuchungenVorhandenError(GeschaeftsregelVerletzt):
    code = "HAT_PREMIUM_BUCHUNGEN"


class BasicBuchungenVorhandenError(GeschaeftsregelVerletzt):
    code = "HAT_BASIC_BUCHUNGEN"


# GR-4 Zeitregeln
class KursVorbeiError(GeschaeftsregelVerletzt):
    code = "KURS_VORBEI"


class StornofristAbgelaufenError(GeschaeftsregelVerletzt):
    code = "STORNOFRIST_ABGELAUFEN"


class StartzeitVergangenError(GeschaeftsregelVerletzt):
    code = "STARTZEIT_VERGANGEN"


# GR-8 Trainer-Verfügbarkeit
class TrainerBelegtError(GeschaeftsregelVerletzt):
    code = "TRAINER_BELEGT"


# GR-5 Mitgliedsdaten
class ZuJungError(GeschaeftsregelVerletzt):
    code = "ZU_JUNG"


class EmailVergebenError(GeschaeftsregelVerletzt):
    code = "EMAIL_VERGEBEN"


# GR-6 Löschschutz: Wer je gebucht hat bzw. gebucht wurde, wird nicht gelöscht,
# damit die Buchungshistorie erhalten bleibt
class HatBuchungenError(GeschaeftsregelVerletzt):
    code = "HAT_BUCHUNGEN"


class KapazitaetZuKleinError(GeschaeftsregelVerletzt):
    code = "KAPAZITAET_ZU_KLEIN"
