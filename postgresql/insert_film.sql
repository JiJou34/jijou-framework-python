INSERT INTO film (titre_film, date_film, duree_film) 
VALUES (%s, %s, %s) 
RETURNING id_film;
