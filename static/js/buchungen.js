// Bereich «Buchungen»: Kurs für ein Mitglied buchen, Buchungen anzeigen, stornieren.
//
// Die Geschäftsregeln (Kapazität, Doppelbuchung, Premium, Zeitregeln) prüft
// der Server. Bei einem Verstoss kommt eine Fehlermeldung zurück, welche hier
// nur angezeigt wird.

// Merkt sich, welche Übersicht nach dem Laden angezeigt werden soll
// (z. B. nach Klick auf «Buchungen» in der Mitgliederliste)
let gewuenschteAuswahl = null;

// Lädt Mitglieder und Kurse für die Auswahllisten und danach die Übersicht
// KLICKPFAD Tab «Buchungen»
//   Präsentation  main.js zeigeBereich("buchungen") -> ladeBuchungsbereich()
//                 -> API.mitglieder() und API.kurse() gleichzeitig ($.when)
//   HTTP          GET /api/mitglieder und GET /api/kurse
//   Service Layer api.py mitglieder_auflisten und kurse_auflisten
//   Business      MitgliedService.alle und KursService.alle
//   Zurück        fuelleAuswahl() füllt die Dropdowns, danach ladeUebersicht()
function ladeBuchungsbereich() {
    $.when(API.mitglieder(), API.kurse())
        .done(function (mitgliederAntwort, kurseAntwort) {
            // $.when liefert pro Aufruf [daten, status, xhr]
            fuelleAuswahl(mitgliederAntwort[0], kurseAntwort[0]);
            ladeUebersicht();
        })
        .fail(zeigeFehler);
}

let alleMitglieder = [];
let alleKurse = [];

function mitgliedText(m) {
    return m.nachname + ", " + m.vorname + (m.abo_typ === "PREMIUM" ? " (Premium)" : "");
}

function kursText(k) {
    let zusatz = k.freie_plaetze === 0 ? "ausgebucht" : k.freie_plaetze + " frei";
    if (k.vergangen) {
        zusatz = "vorbei";
    }
    return formatDatumZeit(k.startzeit) + " · " + k.titel +
        (k.nur_premium ? " (nur Premium)" : "") + " · " + zusatz;
}

// Füllt ein <select> mit Optionen und behält die bisherige Auswahl, falls möglich
function fuelleSelect($select, eintraege, idFeld, textFunktion) {
    const bisher = $select.val();
    $select.empty();
    eintraege.forEach(function (e) {
        $("<option>").val(e[idFeld]).text(textFunktion(e)).appendTo($select);
    });
    if (bisher && $select.find("option[value='" + bisher + "']").length) {
        $select.val(bisher);
    }
}

function fuelleAuswahl(mitglieder, kurse) {
    alleMitglieder = mitglieder;
    alleKurse = kurse;
    fuelleSelect($("#buchung-mitglied"), mitglieder, "mitglied_id", mitgliedText);
    // Zum Buchen nur kommende Kurse anbieten. «vergangen» berechnet der Server
    // (Business Layer). Volle Kurse bleiben drin und zeigen «ausgebucht».
    const kommendeKurse = kurse.filter(function (k) { return !k.vergangen; });
    fuelleSelect($("#buchung-kurs"), kommendeKurse, "kurs_id", kursText);

    if (gewuenschteAuswahl) {
        $("#uebersicht-art").val(gewuenschteAuswahl.art);
    }
    fuelleUebersichtAuswahl();
    if (gewuenschteAuswahl) {
        $("#uebersicht-auswahl").val(gewuenschteAuswahl.id);
        gewuenschteAuswahl = null;
    }
}

// Zweite Auswahlliste der Übersicht: Mitglieder oder Kurse
function fuelleUebersichtAuswahl() {
    const art = $("#uebersicht-art").val();
    if (art === "mitglied") {
        fuelleSelect($("#uebersicht-auswahl"), alleMitglieder, "mitglied_id", mitgliedText);
    } else {
        fuelleSelect($("#uebersicht-auswahl"), alleKurse, "kurs_id", kursText);
    }
    $("#nur-aktive-feld").prop("hidden", art !== "kurs");
}

// KLICKPFAD Übersicht (Dropdowns «Buchungen eines Mitglieds / Teilnehmende
// eines Kurses», Checkbox «nur aktive»)
//   Präsentation  change-Ereignis (unten) -> ladeUebersicht()
//                 -> API.buchungenVonMitglied() oder API.teilnehmende() in api.js
//   HTTP          GET /api/mitglieder/{id}/buchungen
//                 bzw. GET /api/kurse/{id}/buchungen?nur_aktive=true|false
//   Service Layer api.py buchungen_eines_mitglieds bzw. teilnehmende_eines_kurses
//   Business      BuchungService.fuer_mitglied bzw. fuer_kurs (berechnet vergangen, stornierbar)
//   Persistenz    BuchungRepository.find_by_mitglied bzw. find_by_kurs -> Tabelle buchung
//   Zurück        Liste als JSON -> zeigeBuchungen() baut die Tabelle
function ladeUebersicht() {
    const art = $("#uebersicht-art").val();
    const id = $("#uebersicht-auswahl").val();
    if (!id) {
        zeigeBuchungen([]);
        return;
    }
    const anfrage = art === "mitglied"
        ? API.buchungenVonMitglied(id)
        : API.teilnehmende(id, $("#nur-aktive").is(":checked"));
    anfrage.done(zeigeBuchungen).fail(zeigeFehler);
}

function zeigeBuchungen(buchungen) {
    const $tabelle = $("#buchung-tabelle").empty();
    if (buchungen.length === 0) {
        $tabelle.append($("<tr>").append($("<td colspan='6' class='leer'>").text("Keine Buchungen vorhanden.")));
        return;
    }
    buchungen.forEach(function (b) {
        const aktiv = b.status === "AKTIV";
        // vergangen und stornierbar berechnet der Server (Business Layer);
        // das Frontend zeigt nur an und kennt die Stornofrist nicht selbst.
        let anzeige = "Storniert";
        let klasse = "";
        if (aktiv && b.vergangen) {
            anzeige = "Vergangen";
            klasse = "vergangen";
        } else if (aktiv) {
            anzeige = "Aktiv";
            klasse = "aktiv";
        }
        const $aktion = $("<td class='zeilen-aktionen'>");
        if (b.stornierbar) {
            $aktion.append(aktionsButton("Stornieren", "gefahr", function () { storniere(b); }));
        } else if (aktiv && !b.vergangen) {
            $aktion.append($("<small class='nebentext'>").text("Stornofrist abgelaufen"));
        }
        $("<tr>")
            .toggleClass("storniert", !aktiv || b.vergangen)
            .append($("<td>").text(b.mitglied_name))
            .append($("<td>").text(b.kurs_titel))
            .append($("<td>").text(formatDatumZeit(b.kurs_startzeit)))
            .append($("<td>").text(formatDatumZeit(b.buchungszeit)))
            .append($("<td>").append($("<span class='badge'>").addClass(klasse).text(anzeige)))
            .append($aktion)
            .appendTo($tabelle);
    });
}

// KLICKPFAD «Buchen» (Beispiel durch alle Schichten)
//   Präsentation  #buchung-form (index.html) -> submit -> buche()
//                 -> API.buchen() in api.js
//   HTTP          POST /api/buchungen mit {"mitglied_id": 1, "kurs_id": 2}
//   Service Layer api.py kurs_buchen (BuchungRequest in messages.py)
//   Business      BuchungService.buchen (services.py) prüft der Reihe nach:
//                 Mitglied/Kurs vorhanden (404), GR-4 Kurs nicht vorbei,
//                 GR-3 Premium, GR-2 keine Doppelbuchung, GR-1 Kapazität (409)
//   Persistenz    BuchungRepository.find_aktive, count_aktive, save + commit
//                 -> INSERT INTO buchung (Status AKTIV, Buchungszeit = jetzt)
//   Zurück        201 + BuchungResponse -> .done: Meldung, Buchungen des Mitglieds zeigen
//                 Fehler -> .fail(zeigeFehler) in allgemein.js
function buche(event) {
    event.preventDefault();  // Formular nicht klassisch absenden (kein Neuladen)
    const mitgliedId = parseInt($("#buchung-mitglied").val(), 10);
    const kursId = parseInt($("#buchung-kurs").val(), 10);
    if (!mitgliedId || !kursId) {
        zeigeMeldung("Bitte Mitglied und Kurs auswählen.", "fehler");
        return;
    }
    // POST /api/buchungen. Ob gebucht werden darf (GR-1 bis GR-4), entscheidet
    // allein der Server; bei 404/409 zeigt zeigeFehler dessen Meldung an.
    API.buchen(mitgliedId, kursId)
        .done(function (b) {  // b = BuchungResponse als JS-Objekt
            zeigeErfolg(b.mitglied_name + " ist für «" + b.kurs_titel + "» gebucht.");
            // danach die Buchungen dieses Mitglieds anzeigen
            gewuenschteAuswahl = { art: "mitglied", id: b.mitglied_id };
            ladeBuchungsbereich();
        })
        .fail(zeigeFehler);
}

// KLICKPFAD «Stornieren» in der Buchungsliste
//   Präsentation  aktionsButton("Stornieren") in zeigeBuchungen() -> storniere()
//                 -> confirm(...) -> API.stornieren() in api.js
//   HTTP          DELETE /api/buchungen/{id}
//   Service Layer api.py buchung_stornieren
//   Business      BuchungService.stornieren: GR-4, bis 2 Stunden vor Kursbeginn (sonst 409)
//   Persistenz    BuchungRepository.save + commit -> UPDATE buchung SET status = 'STORNIERT'
//                 (Soft Delete: die Zeile bleibt, nur der Status ändert sich)
//   Zurück        200 + Buchung mit neuem Status -> Meldung, Bereich neu laden
function storniere(b) {
    if (!confirm("Buchung von " + b.mitglied_name + " für «" + b.kurs_titel + "» stornieren?")) {
        return;
    }
    API.stornieren(b.buchung_id)
        .done(function () {
            zeigeErfolg("Buchung storniert.");
            ladeBuchungsbereich();  // auch freie Plätze in der Kursauswahl aktualisieren
        })
        .fail(zeigeFehler);
}

// Aus den anderen Bereichen aufgerufen (Buttons «Buchungen» / «Teilnehmende»)
// KLICKPFAD «Buchungen» (Mitgliederzeile) bzw. «Teilnehmende» (Kurszeile)
//   merkt sich die Auswahl -> zeigeBereich("buchungen") in main.js
//   -> ladeBuchungsbereich() -> ladeUebersicht() mit genau diesem Mitglied/Kurs
function zeigeBuchungenVon(art, id) {
    gewuenschteAuswahl = { art: art, id: id };
    zeigeBereich("buchungen");
}

$(document).ready(function () {
    Ansichten.buchungen = ladeBuchungsbereich;

    $("#buchung-form").on("submit", buche);
    $("#uebersicht-art").on("change", function () {
        fuelleUebersichtAuswahl();
        ladeUebersicht();
    });
    $("#uebersicht-auswahl").on("change", ladeUebersicht);
    $("#nur-aktive").on("change", ladeUebersicht);
});
