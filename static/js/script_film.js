/**
 * Gestion des films et consultation TMDB pour la page GestionFilm.
 * 
 * Dépendances : jQuery et DataTables, chargés par le template commun.
 * Ajax évite un rechargement complet ; dataType: "json" décode la réponse du serveur.
 * .done traite le succès HTTP, .fail les refus et erreurs, .always termine le chargement.
 * Le jeton CSRF accompagne les POST ; l'authentification reste contrôlée côté Flask.
 * Les textes externes passent par .text() ou escapeHtml pour éviter une interprétation HTML.
 */
/**
 * Instance DataTables associée au tableau HTML courant.
 */
var tables;

/* 1. Utilitaires : navigateurs, dates et contenu HTML */
/**
 * Affiche une date reçue du serveur au format français.
 * Le fuseau UTC évite un changement de jour lié au fuseau du navigateur.
 * @param {string|null|undefined} dateString - Date interprétable par JavaScript.
 * @returns {string} Date localisée, ou chaîne vide si la valeur est absente.
 */
function convertDate(dateString)	{
    if (!dateString) return "";

    const date = new Date(dateString);
    return date.toLocaleDateString('fr-FR', { timeZone: 'UTC' });
}

/**
 * Prépare une date du serveur pour un champ HTML de type date.
 * @param {string} dateString - Date interprétable par JavaScript.
 * @returns {string} Date AAAA-MM-JJ calculée en UTC.
 */
function inverseDate(dateString)	{
  const date = new Date(dateString);
  
  const annee = date.getUTCFullYear();
  const mois = String(date.getUTCMonth() + 1).padStart(2, '0');
  const jour = String(date.getUTCDate()).padStart(2, '0');
  
  return `${annee}-${mois}-${jour}`;
}

/* 2. Lecture Ajax et représentation locale des films */

/**
 * Copie locale des films : les actions du tableau utilisent ses indices.
 */
var aOfFilms= [];

/**
 * Charge les films en JSON et initialise DataTables après la réponse Ajax.
 * Le tableau local devient la référence des actions d'édition et de suppression.
 */
function loadFilms()	{
    $('#divModalSaving').show();
    var datas = {
        bJSON : 1, 
        csrf_token: document.querySelector('input[name="csrf_token"]').value
    }
    $.ajax({
        type: "POST",
        url: "/ListeFilm",
        async: true,
        data: datas,
        dataType: "json",
        cache: false,
        headers: { Accept: "application/json" }
    })
    .done(function(result) {
        console.log(result);
        aOfFilms= result;

        constructTable();
        tables = $('#table_films').DataTable(configuration);
    })
    .fail(function(xhr, textStatus, errorThrown) {
        console.error("Statut HTTP :", xhr.status);
        console.error("Erreur AJAX :", textStatus, errorThrown);
        console.error("Réponse reçue :", xhr.responseText);
        alert(
            xhr.responseJSON?.error_message ||
            "Impossible de charger les films."
        );
    })
    .always(function() {
        $('#divModalSaving').hide();
    });
}

/**
 * Échappe une valeur avant son insertion dans une chaîne HTML.
 * Le passage par .text() empêche un titre d'être interprété comme du balisage (XSS).
 * @param {*} value - Valeur à afficher, éventuellement absente.
 * @returns {string} Texte échappé pour une insertion HTML.
 */
function escapeHtml(value) {
    return $('<div>').text(String(value ?? '')).html();
}

/**
 * Construit les lignes depuis le tableau local.
 * Les actions utilisent l'indice dans aOfFilms, distinct de l'identifiant SQL.
 */
function constructTable()	{
    var i;

    var sHTML= "";
    sHTML+= "<thead>";
    sHTML+= "<tr>";
    sHTML+= "<th>ID</th>";
    sHTML+= "<th>Titre</th>";
    sHTML+= "<th>Date</th>";
    sHTML+= "<th>Durée</th>";
    sHTML+= "<th>API TMDB</th>";
    sHTML+= "<th></th>";
    sHTML+= "<th></th>";
    sHTML+= "</tr>";
    sHTML+= "</thead>";
    sHTML+= "<tbody>";

    for (i=0; i<aOfFilms.length; i++)	{
        sHTML+= "<tr>";
        sHTML+= "<td>" + aOfFilms[i]["id_film"] + "</td>";
        sHTML+= "<td>" + escapeHtml(aOfFilms[i]["titre_film"]) + "</td>";
        sHTML+= "<td><span style=\"display: none\">" + aOfFilms[i]["date_film"] + "</span>" + convertDate(aOfFilms[i]["date_film"]) + "</td>";
        sHTML+= "<td>" + aOfFilms[i]["duree_film"] + "</td>";
        sHTML+= "<td onClick=\"afficherInfosTmdb(" + i + ")\" align=\"center\"><img src=\"/static/images/logo_tmdb.png\" class=\"logo_tmdb\" alt=\"Détails TMDB\" title=\"Détails TMDB\"></td>";
        sHTML+= "<td onClick=\"editFilm(" + i + ")\" align=\"center\"><img src=\"/static/images/edition.png\" alt=\"Editer\" title=\"Editer\"></td>";
        sHTML+= "<td onClick=\"confirmSupprFilm(" + i + ")\" align=\"center\"><img src=\"/static/images/suppression.png\" alt=\"Supprimer\" title=\"Supprimer\"></td>";
        sHTML+= "</tr>";
    }
    
    sHTML+= "</tbody>";
    $('#table_films').html(sHTML);
}

/**
 * Reconstruit DataTables après modification des données locales.
 * Détruire l'ancienne instance évite une double initialisation sur le même tableau.
 */
function rebuildDatable()	{
    tables.clear();
    tables.destroy();
    constructTable();
    tables = $('#table_films').DataTable(configuration);
}

/**
 * Rétablit le mode ajout après une sauvegarde ou une annulation d'édition.
 */
function clearForm()	{
    $("#id_film").attr("type", "hidden");
    $('#id_film').val("");
    $('#titre_film').val("");
    $('#date_film').val("");
    $('#duree_film').val("");
    $('#btn_ajouter').show();
    $('#btn_modifier').hide();
    $('#btn_annuler').hide();
    $('H1').html("Ajout d'un film");
}

/* 3. Écritures Ajax : ajout, modification et suppression */

/**
 * Envoie le nouveau film et actualise la copie locale après confirmation du serveur.
 * Le champ id du JSON est l'identifiant créé ; ce n'est pas un nombre de lignes.
 */
function ajoutFilm()	{
    $('#divModalSaving').show();
    var datas = {
        bJSON : 1, 
        titre_film: $('#titre_film').val(),
        date_film: $('#date_film').val(),
        duree_film: $('#duree_film').val(),
        csrf_token: document.querySelector('input[name="csrf_token"]').value
    }
    $.ajax({
        type: "POST",
        url: "SaveFilm",
        async: true,
        data: datas,
        dataType: "json",
        cache: false,
        headers: { Accept: "application/json" }
    })
    .done(function(result) {
        
        if (!Array.isArray(result) || !result[0] ||
            typeof result[0].id !== "number") {
            console.error("Réponse inattendue :", result);
            alert("Le serveur a retourné une réponse inattendue.");
            return;
        }

        if (result[0].id === 0) {
            alert("Aucune ligne ajoutée.");
            return;
        }

        aOfFilms.push({
            id_film: result[0].id,
            titre_film: datas.titre_film,
            date_film: datas.date_film,
            duree_film: datas.duree_film
        });

        rebuildDatable();

        clearForm();
    })
    .fail(function(xhr, textStatus, errorThrown) {
        
        console.error("Statut HTTP :", xhr.status);
        console.error("Erreur AJAX :", textStatus, errorThrown);
        console.error("Réponse reçue :", xhr.responseText);

        const erreurs = xhr.responseJSON?.errors;

        if (erreurs) {
            alert(Object.values(erreurs).flat().join("\n"));
        } else {
            alert(
                xhr.responseJSON?.error_message ||
                "Impossible d'ajouter le film."
            );
        }
    })
    .always(function() {
        $('#divModalSaving').hide();
    });
}

/**
 * Envoie les modifications du film en cours d'édition.
 * La copie locale n'est actualisée qu'après confirmation de l'écriture SQL.
 */
function majFilm()	{
    $('#divModalSaving').show();
    var datas = {
        bJSON : 1, 
        id_film: $('#id_film').val(),
        titre_film: $('#titre_film').val(),
        date_film: $('#date_film').val(),
        duree_film: $('#duree_film').val(),
        csrf_token: document.querySelector('input[name="csrf_token"]').value
    }
    $.ajax({
        type: "POST",
        url: "UpdateFilm",
        async: true,
        data: datas,
        dataType: "json",
        cache: false,
        headers: { Accept: "application/json" }
    })
    .done(function(result) {
        
        if (!Array.isArray(result) || !result[0] ||
            typeof result[0].nb !== "number") {
            console.error("Réponse inattendue :", result);
            alert("Le serveur a retourné une réponse inattendue.");
            return;
        }

        if (result[0].nb === 0) {
            alert("Aucune ligne modifiée : les valeurs sont peut-être identiques, ou le film n'existe plus.");
            return;
        }

        aOfFilms[iIndiceEditionEncours]["id_film"] = datas.id_film;
        aOfFilms[iIndiceEditionEncours]["titre_film"] = datas.titre_film;
        aOfFilms[iIndiceEditionEncours]["date_film"] = datas.date_film;
        aOfFilms[iIndiceEditionEncours]["duree_film"] = datas.duree_film;

        rebuildDatable();

        clearForm();
    })
    .fail(function(xhr, textStatus, errorThrown) {
        
        console.error("Statut HTTP :", xhr.status);
        console.error("Erreur AJAX :", textStatus, errorThrown);
        console.error("Réponse reçue :", xhr.responseText);

        const erreurs = xhr.responseJSON?.errors;

        if (erreurs) {
            alert(Object.values(erreurs).flat().join("\n"));
        } else {
            alert(
                xhr.responseJSON?.error_message ||
                "Impossible de modifier le film."
            );
        }
    })
    .always(function() {
        $('#divModalSaving').hide();
    });
}

/**
 * Indice conservé entre l'ouverture de la confirmation et sa validation.
 */
let iIndiceSupprToKeep;
/**
 * Ouvre la confirmation et mémorise le film concerné.
 * @param {number} iIndiceSuppr - Position dans aOfFilms, pas identifiant SQL.
 */
function confirmSupprFilm(iIndiceSuppr)	{
    iIndiceSupprToKeep = iIndiceSuppr;
    $('#film-title').text(aOfFilms[iIndiceSupprToKeep]["titre_film"]);
    $('#confirm-modal').css('display', 'flex').hide().fadeIn(1200);
}

/**
 * Ferme la confirmation sans envoyer de demande de suppression.
 */
function cancelSupprFilm() {
    $('#confirm-modal').fadeOut(1200);
}

/**
 * Supprime le film confirmé et actualise l'affichage après succès.
 * Un résultat sans ligne supprimée ne doit pas être traité comme une suppression réussie.
 */
function supprimFilm()	{
    $('#divModalSaving').show();
    var datas = {
        bJSON : 1, 
        id_film: aOfFilms[iIndiceSupprToKeep]["id_film"], 
        csrf_token: document.querySelector('input[name="csrf_token"]').value
    }
    $.ajax({
        type: "POST",
        url: "SupprFilm",
        async: true,
        data: datas,
        dataType: "json",
        cache: false,
        headers: { Accept: "application/json" }
    })
    .done(function(result) {
        
        if (!Array.isArray(result) || !result[0] ||
            typeof result[0].nb !== "number") {
            console.error("Réponse inattendue :", result);
            alert("Le serveur a retourné une réponse inattendue.");
            return;
        }

        if (result[0].nb === 0) {
            alert("Aucune ligne supprimée : le film n'existe peut-être plus.");
            return;
        }

        aOfFilms.splice(iIndiceSupprToKeep, 1);
        rebuildDatable();
        clearForm();
        cancelSupprFilm();
    })
    .fail(function(xhr) {
        
        const erreurs = xhr.responseJSON?.errors;

        if (erreurs) {
            alert(Object.values(erreurs).flat().join("\n"));
        } else {
            alert(
                xhr.responseJSON?.error_message ||
                "Impossible de supprimer le film."
            );
        }
    })
    .always(function() {
        $('#divModalSaving').hide();
    });
}

/* 4. Consultation TMDB : recherche, choix et fiche détaillée */

/**
 * État propre à TMDB : demande active, film local et recherche précédente.
 */
const etatTmdb = { sequence: 0, requete: null, filmId: null, recherche: null };

/**
 * Annule l'appel et invalide ses éventuelles réponses tardives.
 * Le compteur protège aussi l'affichage si l'annulation arrive trop tard côté réseau.
 */
function annulerRequeteTmdb() {
    etatTmdb.sequence += 1;
    if (etatTmdb.requete) {
        etatTmdb.requete.abort();
        etatTmdb.requete = null;
    }
}

/**
 * Affiche un message en texte brut pour ne pas interpréter de HTML externe.
 * @param {string} message - Information de chargement, de résultat ou d'erreur.
 */
function messageTmdb(message) {
    $("#tmdb-message").text(message);
}

/**
 * Interroge un contrôleur privé avec le jeton CSRF de la page.
 * Seule la dernière demande peut actualiser la modale ; les réponses précédentes sont ignorées.
 * @param {string} route - Nom du contrôleur Flask, pas une URL du fournisseur TMDB.
 * @param {Object} donnees - Champs envoyés comme données de formulaire.
 * @param {function(Object): void} succes - Traitement de la réponse JSON décodée.
 */
function appelerTmdb(route, donnees, succes) {
    annulerRequeteTmdb();
    const sequence = etatTmdb.sequence;
    messageTmdb("Chargement en cours…");
    etatTmdb.requete = $.ajax({
        url: "/" + route,
        method: "POST",
        dataType: "json",
        headers: { Accept: "application/json" },
        data: { ...donnees, csrf_token: $('input[name="csrf_token"]').val() },
        timeout: 25000
    }).done(function (reponse) {
        if (sequence !== etatTmdb.sequence) return;
        messageTmdb("");
        succes(reponse);
    }).fail(function (xhr, statut) {
        if (sequence !== etatTmdb.sequence || statut === "abort") return;
        const erreurs = xhr.responseJSON?.errors;
        const message = xhr.responseJSON?.error_message
            || (erreurs ? Object.values(erreurs).flat().join(" ") : null)
            || (statut === "timeout" ? "TMDB met trop de temps à répondre. Réessayez."
                : "Impossible de consulter TMDB. Réessayez plus tard.");
        messageTmdb(message);
    }).always(function () {
        if (sequence === etatTmdb.sequence) etatTmdb.requete = null;
    });
}

/**
 * Ajoute une affiche uniquement si son URL appartient au domaine TMDB prévu.
 * Une image indisponible est retirée sans empêcher la lecture de la fiche.
 * @param {jQuery} parent - Élément qui recevra l'image.
 * @param {Object} film - Résultat contenant éventuellement affiche_url.
 */
function ajouterAfficheTmdb(parent, film) {
    if (typeof film.affiche_url !== "string"
        || !/^https:\/\/image\.tmdb\.org\/t\/p\/w500\/[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)$/.test(film.affiche_url)) return;
    $("<img>", { class: "tmdb-poster", alt: "Affiche", loading: "lazy" })
        .attr("src", film.affiche_url)
        .on("error", function () { $(this).remove(); })
        .appendTo(parent);
}

/**
 * Démarre une recherche TMDB pour le film sélectionné dans le tableau.
 * @param {number} iIndice - Position du film dans aOfFilms.
 */
function afficherInfosTmdb(iIndice) {
    const film = aOfFilms[iIndice];
    if (!film) return;
    annulerRequeteTmdb();
    etatTmdb.filmId = film.id_film;
    etatTmdb.recherche = null;
    $("#tmdb-results, #tmdb-detail").empty();
    $("#tmdb-back, #tmdb-pagination").prop("hidden", true);
    $("#tmdb-local").text(film.titre_film);
    const modale = document.getElementById("tmdb-modal");
    if (!modale.open) modale.showModal();
    rechercherTmdb(1);
}

/**
 * Demande une page de correspondances pour le film local courant.
 * Le serveur retrouve le titre depuis l'identifiant SQL transmis.
 * @param {number} page - Numéro de page TMDB, à partir de 1.
 */
function rechercherTmdb(page) {
    $("#tmdb-detail").empty();
    $("#tmdb-results").empty();
    $("#tmdb-back, #tmdb-pagination").prop("hidden", true);
    appelerTmdb("RechercheTmdb", { id_film: etatTmdb.filmId, page_tmdb: page }, function (reponse) {
        etatTmdb.recherche = reponse;
        afficherResultatsTmdb();
    });
}

/**
 * Propose un choix explicite parmi les correspondances, même s'il n'y en a qu'une.
 * La recherche mémorisée permet le retour à la liste sans nouvel appel réseau.
 */
function afficherResultatsTmdb() {
    const reponse = etatTmdb.recherche;
    if (!reponse) return;
    const liste = $("#tmdb-results").empty();
    $("#tmdb-detail").empty();
    $("#tmdb-back").prop("hidden", true);
    $("#tmdb-local").text(reponse.film_local.titre
        + (reponse.film_local.annee ? " (" + reponse.film_local.annee + ")" : ""));
    messageTmdb(reponse.results.length ? "Choisissez le film correspondant." : "Aucun film trouvé sur TMDB.");
    reponse.results.forEach(function (film) {
        const bouton = $("<button>", { type: "button", class: "tmdb-choice" });
        ajouterAfficheTmdb(bouton, film);
        $("<span>").text((film.titre || film.titre_original || "Titre indisponible")
            + (film.date_sortie ? " (" + film.date_sortie.slice(0, 4) + ")" : " (année inconnue)"))
            .appendTo(bouton);
        bouton.on("click", function () { chargerDetailTmdb(film.id_tmdb); }).appendTo(liste);
    });
    $("#tmdb-pagination").prop("hidden", reponse.total_pages <= 1);
    $("#tmdb-page").text("Page " + reponse.page + " / " + reponse.total_pages);
    $("#tmdb-previous").prop("disabled", reponse.page <= 1);
    $("#tmdb-next").prop("disabled", reponse.page >= reponse.total_pages);
}

/**
 * Charge la fiche choisie sans modifier le film de la base locale.
 * @param {number} idTmdb - Identifiant du fournisseur, distinct de id_film.
 */
function chargerDetailTmdb(idTmdb) {
    $("#tmdb-results, #tmdb-detail").empty();
    $("#tmdb-pagination").prop("hidden", true);
    $("#tmdb-back").prop("hidden", false);
    appelerTmdb("DetailTmdb", { id_tmdb: idTmdb }, function (reponse) {
        const film = reponse.film;
        const fiche = $("#tmdb-detail").empty();
        $("<h3>").text(film.titre || film.titre_original || "Titre indisponible").appendTo(fiche);
        ajouterAfficheTmdb(fiche, film);
        $("<p>").text("Sortie : " + (film.date_sortie || "non renseignée")
            + " — Durée : " + (film.duree == null ? "non renseignée" : film.duree + " min")).appendTo(fiche);
        $("<p>").text("Genres : " + (film.genres.join(", ") || "non renseignés")).appendTo(fiche);
        $("<p>").text("Note : " + (film.note == null ? "non renseignée" : film.note + "/10")
            + " (" + (film.nombre_votes ?? 0) + " votes)").appendTo(fiche);
        $("<p>").text(film.resume || "Aucun résumé disponible.").appendTo(fiche);
        $("<a>", { target: "_blank", rel: "noopener noreferrer" })
            .attr("href", "https://www.themoviedb.org/movie/" + encodeURIComponent(film.id_tmdb))
            .text("Voir la fiche sur TMDB").appendTo(fiche);
    });
}

$(function () {
    const modale = document.getElementById("tmdb-modal");
    if (!modale) return;
    $("#tmdb-close").on("click", function () { modale.close(); });
    $(modale).on("close", annulerRequeteTmdb);
    $("#tmdb-back").on("click", function () {
        annulerRequeteTmdb();
        afficherResultatsTmdb();
    });
    $("#tmdb-previous").on("click", function () { rechercherTmdb(etatTmdb.recherche.page - 1); });
    $("#tmdb-next").on("click", function () { rechercherTmdb(etatTmdb.recherche.page + 1); });
});

/* 5. Passage du tableau au formulaire d'édition */

/**
 * Indice conservé pour reporter les changements dans le tableau local.
 */
var iIndiceEditionEncours;
/**
 * Préremplit le formulaire et active le mode modification.
 * @param {number} iIndiceEdit - Position du film dans aOfFilms.
 */
function editFilm(iIndiceEdit)	{
    iIndiceEditionEncours= iIndiceEdit;
    $("#id_film").attr("type", "text");
    $('#id_film').val(aOfFilms[iIndiceEdit]["id_film"]);
    $('#titre_film').val(aOfFilms[iIndiceEdit]["titre_film"]);
    $('#date_film').val(inverseDate(aOfFilms[iIndiceEdit]["date_film"]));
    $('#duree_film').val(aOfFilms[iIndiceEdit]["duree_film"]);
    $('#btn_ajouter').hide();
    $('#btn_modifier').show();
    $('#btn_annuler').show();
    $('H1').html("Modification d'un film");
}

/* 6. Présentation, tri et pagination DataTables */

/**
 * Options communes aux créations et reconstructions de DataTables.
 * Les sept colonnes doivent rester alignées avec celles de constructTable().
 */
const configuration = {
    "stateSave": false,
    "order": [[2, "asc"]],
    "pagingType": "simple_numbers",
    "searching": true,
    "lengthMenu": [[10, 25, 50, -1], [10, 25, 50, "Tous"]], 
    "language": {
        "info": "Films _START_ à _END_ sur _TOTAL_ sélectionnées",
        "emptyTable": "Aucun film",
        "lengthMenu": "_MENU_ films par page",
        "search": "Rechercher : ",
        "zeroRecords": "Aucun résultat de recherche",
        "paginate": {
            "previous": "Précédent",
            "next": "Suivant"
        },
        "sInfoFiltered":   "(filtr&eacute; de _MAX_ &eacute;l&eacute;ments au total)",
        "sInfoEmpty":      "Films 0 à 0 sur 0 sélectionnée",
    },
    "columns": [
        {
            "orderable": true
        },
        {
            "orderable": true
        },
        {
            "orderable": true
        },
        {
            "orderable": true
        },
        {
            "orderable": false
        },
        {
            "orderable": false
        },
        {
            "orderable": false
        }
    ],
    'retrieve': true
};
