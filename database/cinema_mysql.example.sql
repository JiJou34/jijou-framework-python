-- Schema initial sans donnees utilisateur ni donnees metier.

SET SQL_MODE = "NO_AUTO_VALUE_ON_ZERO";
START TRANSACTION;
SET time_zone = "+00:00";

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!40101 SET NAMES utf8mb4 */;

CREATE TABLE `acteur` (
  `id_acteur` int NOT NULL,
  `nom_acteur` varchar(20) NOT NULL,
  `prenom_acteur` varchar(20) NOT NULL,
  `nationalite_acteur` varchar(20) NOT NULL,
  `age_acteur` int DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `film` (
  `id_film` int NOT NULL,
  `titre_film` varchar(100) DEFAULT NULL,
  `date_film` date DEFAULT NULL,
  `duree_film` int DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `film__acteur` (
  `id_film` int NOT NULL,
  `id_acteur` int NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE `utilisateur` (
  `id_utilisateur` int NOT NULL,
  `pseudo_utilisateur` varchar(50) NOT NULL,
  `email_utilisateur` varchar(50) NOT NULL,
  `mdp_utilisateur` varchar(500) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

ALTER TABLE `acteur`
  ADD PRIMARY KEY (`id_acteur`);

ALTER TABLE `film`
  ADD PRIMARY KEY (`id_film`);

ALTER TABLE `film__acteur`
  ADD PRIMARY KEY (`id_film`,`id_acteur`),
  ADD KEY `FK_film__acteur_id_acteur` (`id_acteur`);

ALTER TABLE `utilisateur`
  ADD PRIMARY KEY (`id_utilisateur`),
  ADD CONSTRAINT `uq_utilisateur_email` UNIQUE (`email_utilisateur`);

ALTER TABLE `acteur`
  MODIFY `id_acteur` int NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=1;

ALTER TABLE `film`
  MODIFY `id_film` int NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=1;

ALTER TABLE `utilisateur`
  MODIFY `id_utilisateur` int NOT NULL AUTO_INCREMENT, AUTO_INCREMENT=1;

ALTER TABLE `film__acteur`
  ADD CONSTRAINT `FK_film__acteur_id_acteur` FOREIGN KEY (`id_acteur`) REFERENCES `acteur` (`id_acteur`),
  ADD CONSTRAINT `FK_film__acteur_id_film` FOREIGN KEY (`id_film`) REFERENCES `film` (`id_film`);
COMMIT;

/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
