// Gemeinsame Hilfsfunktionen der View-Logik, welche alle Bereiche nutzen:
// Meldungen anzeigen, Werte formatieren, Formulare auslesen.

// Jeder Bereich (mitglieder.js, kurse.js, buchungen.js) trägt hier eine
// Funktion ein, welche seine Daten neu vom Server lädt.
const Ansichten = {};

// ------------------------------------------------------------------ Meldungen

let meldungTimer = null;

function zeigeMeldung(text, art) {
    // art: "erfolg" oder "fehler"
    clearTimeout(meldungTimer);
    $("#meldung")
        .empty()
        .append($("<span>").text(text))
        .append($("<button type='button' class='meldung-schliessen' aria-label='Meldung schliessen'>").text("×"))
        .removeClass("erfolg fehler")
        .addClass(art)
        .prop("hidden", false);
    // Erfolgsmeldungen verschwinden von selbst. Fehlermeldungen bleiben stehen,
    // bis man sie wegklickt, damit man sie nicht verpasst.
    if (art === "erfolg") {
        meldungTimer = setTimeout(schliesseMeldung, 4000);
    }
}

function schliesseMeldung() {
    clearTimeout(meldungTimer);
    $("#meldung").prop("hidden", true);
}

// Klick auf das × schliesst die Meldung (der Knopf wird bei jeder Meldung neu erzeugt,
// darum wird der Klick auf dem festen Element #meldung abgefangen)
$(document).on("click", "#meldung .meldung-schliessen", schliesseMeldung);

function zeigeErfolg(text) {
    zeigeMeldung(text, "erfolg");
}

// Wird bei .fail(...) eines AJAX-Aufrufs verwendet.
// Der Server schickt bei fachlichen Fehlern (404, 400, 409)
// {"detail": "Meldung", "code": "..."}, bei ungültigen Eingaben (422)
// eine Liste in "detail" (Prüfung durch Pydantic im Service Layer).
function zeigeFehler(xhr) {
    let text = "Der Server ist nicht erreichbar.";
    const antwort = xhr.responseJSON;
    if (antwort && typeof antwort.detail === "string") {
        text = antwort.detail;
    } else if (antwort && Array.isArray(antwort.detail)) {
        const felder = antwort.detail.map(function (f) {
            return f.loc[f.loc.length - 1];
        });
        text = "Ungültige Eingabe bei: " + felder.join(", ");
    } else if (xhr.status) {
        text = "Fehler " + xhr.status + " vom Server.";
    }
    zeigeMeldung(text, "fehler");
}

// ------------------------------------------------------------------ Formatierung

// "2026-11-26" -> "26.11.2026"
function formatDatum(isoDatum) {
    const teile = isoDatum.substring(0, 10).split("-");
    return teile[2] + "." + teile[1] + "." + teile[0];
}

// "2026-11-26T18:00:00" -> "26.11.2026 18:00"
function formatDatumZeit(isoZeit) {
    return formatDatum(isoZeit) + " " + isoZeit.substring(11, 16);
}

// Liest alle Felder eines Formulars in ein Objekt {name: wert}
function formularDaten($form) {
    const daten = {};
    $form.serializeArray().forEach(function (feld) {
        daten[feld.name] = feld.value.trim();
    });
    return daten;
}

// Clientseitige Prüfung der Pflichtfelder (nur für die Benutzerfreundlichkeit,
// die verbindliche Prüfung macht der Server). Zeigt die Meldungen des Browsers.
function formularGueltig($form) {
    return $form[0].reportValidity();
}

// Hängt einem Element eine Erklärung an, die beim Darüberfahren mit der Maus
// (oder beim Ansteuern mit der Tastatur) erscheint. Eigener Tooltip per CSS
// (data-tooltip, siehe main.css) statt des title-Attributs: dessen Wartezeit
// bestimmt der Browser (oft 1 bis 3 Sekunden) und lässt sich nicht ändern.
function mitErklaerung($element, text) {
    return $element
        .attr("data-tooltip", text)
        .attr("tabindex", 0)                              // per Tab erreichbar
        .attr("aria-label", $element.text() + ": " + text); // für Screenreader
}

// Button für eine Aktion in einer Tabellenzeile
function aktionsButton(text, klasse, aktion) {
    return $("<button>").text(text).addClass(klasse).on("click", aktion);
}
