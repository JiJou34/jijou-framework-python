/**
 * Tests de la consultation TMDB avec un DOM minimal et des appels Ajax simulés.
 * Exécution : node --test tests/test_tmdb_ui.cjs
 */
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

/** Charge le vrai JavaScript sans navigateur, serveur ni requête réseau. */
function environnement() {
    const elements = new Map();
    const appels = [];
    const prets = [];
    class Element {
        constructor() { this.children = []; this.props = {}; this.events = {}; this.texte = ""; }
        empty() { this.children = []; this.texte = ""; return this; }
        text(v) { if (v === undefined) return this.texte; this.texte = String(v); return this; }
        prop(k, v) { this.props[k] = v; return this; }
        attr(k, v) { this.props[k] = v; return this; }
        val() { return "csrf-factice"; }
        on(k, f) { this.events[k] = f; return this; }
        appendTo(parent) { parent.children.push(this); return this; }
        remove() { this.removed = true; return this; }
        html() { throw new Error("Les données TMDB ne doivent pas être injectées comme HTML."); }
    }
    const modale = new Element();
    modale.open = false;
    modale.showModal = () => { modale.open = true; };
    modale.close = () => { modale.open = false; modale.events.close(); };
    function $(selecteur, attributs) {
        if (typeof selecteur === "function") { prets.push(selecteur); return; }
        if (typeof selecteur !== "string") return selecteur;
        if (selecteur.startsWith("<")) {
            const e = new Element(); Object.assign(e.props, attributs); return e;
        }
        if (selecteur.includes(",")) {
            const groupe = selecteur.split(",").map(s => $(s.trim()));
            return {
                empty() { groupe.forEach(e => e.empty()); return this; },
                prop(k, v) { groupe.forEach(e => e.prop(k, v)); return this; }
            };
        }
        if (!elements.has(selecteur)) elements.set(selecteur, new Element());
        return elements.get(selecteur);
    }
    $.ajax = options => {
        const req = {
            options, aborted: false,
            done(f) { this.success = f; return this; },
            fail(f) { this.failure = f; return this; },
            always(f) { this.complete = f; return this; },
            abort() { this.aborted = true; this.failure({}, "abort"); this.complete(); },
            resolve(data) { this.success(data); this.complete(); },
            reject(data, status = "error") { this.failure({ responseJSON: data }, status); this.complete(); }
        };
        appels.push(req);
        return req;
    };
    const contexte = vm.createContext({ $, document: { getElementById: () => modale }, console });
    vm.runInContext(fs.readFileSync(path.join(__dirname, "../static/js/script_film.js"), "utf8"), contexte);
    prets.forEach(f => f());
    contexte.aOfFilms = [{ id_film: 9, titre_film: "Film local" }, { id_film: 10, titre_film: "Autre film" }];
    return { contexte, $, appels, modale };
}

const recherche = {
    film_local: { titre: "Film local", annee: "1983" },
    results: [{ id_tmdb: 42, titre: '<img src=x onerror="alert(1)">', date_sortie: "1983-01-15", affiche_url: null }],
    page: 1, total_pages: 2
};

test("ouverture, CSRF, choix explicite et fiche sans injection HTML", () => {
    const { contexte, $, appels, modale } = environnement();
    contexte.afficherInfosTmdb(0);
    assert.equal(modale.open, true);
    assert.equal(appels[0].options.url, "/RechercheTmdb");
    assert.equal(appels[0].options.data.id_film, 9);
    assert.equal(appels[0].options.data.csrf_token, "csrf-factice");
    appels[0].resolve(recherche);
    assert.equal(appels.length, 1);
    const choix = $("#tmdb-results").children[0];
    assert.match(choix.children[0].texte, /<img/);
    choix.events.click();
    assert.equal(appels[1].options.url, "/DetailTmdb");
    assert.equal(appels[1].options.data.id_tmdb, 42);
    appels[1].resolve({ film: {
        id_tmdb: 42, titre: "Film", genres: [], resume: "<script>attaque</script>",
        duree: null, note: null, nombre_votes: 0
    } });
    assert.ok($("#tmdb-detail").children.some(e => e.texte === "<script>attaque</script>"));
    $("#tmdb-back").events.click();
    assert.equal($("#tmdb-results").children.length, 1);
    assert.equal(appels.length, 2);
});

test("une réponse ancienne ne remplace pas le film courant", () => {
    const { contexte, $, appels } = environnement();
    contexte.afficherInfosTmdb(0);
    contexte.afficherInfosTmdb(1);
    assert.equal(appels[0].aborted, true);
    appels[0].resolve(recherche);
    assert.equal($("#tmdb-results").children.length, 0);
    appels[1].resolve({ ...recherche, film_local: { titre: "Autre film" } });
    assert.equal($("#tmdb-local").texte, "Autre film");
});

test("fermer annule l'appel et ignore ses réponses tardives", () => {
    const { contexte, $, appels, modale } = environnement();
    contexte.afficherInfosTmdb(0);
    $("#tmdb-close").events.click();
    assert.equal(modale.open, false);
    assert.equal(appels[0].aborted, true);
    appels[0].resolve(recherche);
    assert.equal($("#tmdb-results").children.length, 0);
});

test("pagination, absence de résultat et erreurs utilisateur", () => {
    const { contexte, $, appels } = environnement();
    contexte.afficherInfosTmdb(0);
    appels[0].resolve(recherche);
    $("#tmdb-next").events.click();
    assert.equal(appels[1].options.data.page_tmdb, 2);
    appels[1].resolve({ ...recherche, results: [], page: 2 });
    assert.match($("#tmdb-message").texte, /Aucun film/);
    $("#tmdb-previous").events.click();
    appels[2].reject({ error_message: "Session expirée" });
    assert.equal($("#tmdb-message").texte, "Session expirée");
    contexte.rechercherTmdb(1);
    appels[3].reject(undefined, "timeout");
    assert.match($("#tmdb-message").texte, /trop de temps/);
});

test("un domaine externe ne devient pas une affiche", () => {
    const { contexte, $ } = environnement();
    contexte.ajouterAfficheTmdb($("#tmdb-detail"), { affiche_url: "https://evil.test/a.jpg" });
    assert.equal($("#tmdb-detail").children.length, 0);
    contexte.ajouterAfficheTmdb($("#tmdb-detail"), { affiche_url: "https://image.tmdb.org/t/p/w500/test.jpg" });
    assert.equal($("#tmdb-detail").children.length, 1);
});
