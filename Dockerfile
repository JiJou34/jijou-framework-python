# L'environnement Linux évite de dépendre du Python installé sur Windows.
FROM python:3.14-slim-bookworm

# Évite les fichiers .pyc et affiche immédiatement les journaux dans Docker.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copier les dépendances séparément permet de réutiliser le cache Docker
# lorsque seuls les fichiers de l'application changent.
COPY requirements.txt requirements_mysql.txt requirements_postgresql.txt requirements-dev.txt ./

# Les deux pilotes permettent de changer de moteur sans reconstruire l'image.
# Les outils de test sont inclus pour les exercices et validations des stagiaires.
RUN python -m pip install --no-cache-dir \
    -r requirements.txt \
    -r requirements_mysql.txt \
    -r requirements_postgresql.txt \
    -r requirements-dev.txt

COPY . .

# Le serveur applicatif ne doit pas fonctionner avec les droits root.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/logs /app/dist \
    && chown -R appuser:appuser /app
USER appuser

# Ce port décrit celui de Flask ; sa publication sera définie dans Compose.
EXPOSE 5000

# Gunicorn importe l'objet Flask « app » depuis le module app.py.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--access-logfile", "-", "--error-logfile", "-", "docker_app:app"]
