-- Les stagiaires pourront remplacer NULL par leur colonne de chemin local.
-- Ne jamais utiliser SELECT * : seuls ces champs sont destinés au catalogue.
SELECT id_film, titre_film, date_film, duree_film,
       NULL AS chemin_affiche
FROM film
ORDER BY titre_film, id_film;
