/** Tests du circuit AJAX : ni navigateur réel ni dépendance JavaScript supplémentaire. */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

function preparer() {
    let soumettre;
    const etat = { disabled: false, hidden: true, texte: "", appels: 0 };
    const formulaire = {
        on(event, action) { soumettre = action; },
        attr() { return "/GenererSite"; },
        serialize() { return "csrf_token=jeton-test"; }
    };
    const bouton = { prop(nom, valeur) {
        if (valeur === undefined) return etat.disabled;
        etat.disabled = valeur;
    }};
    const message = { text(valeur) { etat.texte = valeur; }};
    function $(selecteur) {
        if (selecteur === "#lien-catalogue") return { prop(nom, valeur) { etat.hidden = valeur; } };
        if (selecteur === "#btn-generer-site") return bouton;
        if (selecteur === "#message-generation") return message;
        return formulaire;
    }
    $.ajax = function (options) {
        etat.appels++;
        etat.options = options;
        const requete = {
            done(action) { etat.succes = action; return requete; },
            fail(action) { etat.echec = action; return requete; },
            always(action) { etat.fin = action; return requete; }
        };
        return requete;
    };
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../static/js/script_catalogue.js"), "utf8"), { $ });
    etat.clic = () => soumettre.call(formulaire, { preventDefault() {} });
    return etat;
}

test("POST, CSRF, nombre exporté et protection contre le double clic", () => {
    const etat = preparer();
    etat.clic();
    assert.equal(etat.options.type, "POST");
    assert.equal(etat.options.url, "/GenererSite");
    assert.equal(etat.options.data, "csrf_token=jeton-test");
    assert.equal(etat.options.headers.Accept, "application/json");
    etat.clic();
    assert.equal(etat.appels, 1);
    etat.succes({ nb_films: 2 });
    assert.match(etat.texte, /2 film/);
    assert.equal(etat.hidden, false);
    etat.fin();
    assert.equal(etat.disabled, false);
    etat.clic();
    assert.equal(etat.hidden, true);
});

test("catalogue vide confirmé", () => {
    const etat = preparer();
    etat.clic();
    etat.succes({ nb_films: 0 });
    assert.match(etat.texte, /0 film/);
});

test("message public ou erreur réseau, puis bouton réactivé", () => {
    for (const reponse of [{ responseJSON: { error_message: "Session expirée" } }, {}]) {
        const etat = preparer();
        etat.clic();
        etat.echec(reponse);
        assert.match(etat.texte, /Génération impossible/);
        assert.match(etat.texte, /Ne publie pas/);
        assert.equal(etat.hidden, true);
        etat.fin();
        assert.equal(etat.disabled, false);
    }
});
