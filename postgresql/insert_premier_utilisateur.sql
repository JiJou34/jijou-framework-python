INSERT INTO utilisateur (pseudo_utilisateur, email_utilisateur, mdp_utilisateur)
VALUES (%s, %s, %s)
RETURNING id_utilisateur;
