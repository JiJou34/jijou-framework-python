/**
 * Génération du catalogue depuis le menu privé.
 * Le formulaire fournit l’URL et le jeton CSRF ; jQuery décode le JSON.
 * Le serveur contrôle toujours la session et le verrou de génération.
 */
$("#form-generer-site").on("submit", function (evenement) {
    evenement.preventDefault();
    const formulaire = $(this);
    const bouton = $("#btn-generer-site");
    const message = $("#message-generation");
    const lien = $("#lien-catalogue");

    // Évite les doubles clics dans cette page ; le verrou protège aussi côté Python.
    if (bouton.prop("disabled")) {
        return;
    }
    bouton.prop("disabled", true);
    lien.prop("hidden", true);
    message.text("Génération du catalogue en cours…");

    $.ajax({
        type: "POST",
        url: formulaire.attr("action"),
        data: formulaire.serialize(),
        dataType: "json",
        headers: { Accept: "application/json" }
    })
    .done(function (resultat) {
        // .text() empêche l’interprétation d’un éventuel contenu comme du HTML.
        message.text("Catalogue généré : " + resultat.nb_films + " film(s) exporté(s).");
        // Le lien défini dans le template devient visible uniquement après succès.
        lien.prop("hidden", false);
    })
    .fail(function (reponse) {
        let detail = "Vérifie ta connexion ou réessaie plus tard.";
        if (reponse.responseJSON && reponse.responseJSON.error_message) {
            detail = reponse.responseJSON.error_message;
        }
        message.text("Génération impossible. " + detail + " Ne publie pas le catalogue.");
    })
    .always(function () {
        bouton.prop("disabled", false);
    });
});
