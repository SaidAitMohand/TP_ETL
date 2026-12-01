
FROM jupyter/scipy-notebook:latest

USER root




# Installer uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Créer l'environnement virtuel et installer les dépendances
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
ENV UV_LINK_MODE=copy

COPY requirements.txt /tmp/requirements.txt

RUN uv venv /opt/venv \
    && uv pip install --python /opt/venv/bin/python \
       -r /tmp/requirements.txt

# Utiliser l'environnement virtuel par défaut
ENV PATH="/opt/venv/bin:${PATH}"

USER ${NB_UID}

