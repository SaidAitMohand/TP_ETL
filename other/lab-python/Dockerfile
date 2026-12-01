FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_CACHE_DIR=/root/.cache/uv \
    #PATH="/opt/venv/bin:/root/.local/bin:$PATH"
    PATH="/opt/venv/bin:/root/.local/bin:/usr/local/bin:/usr/bin:/bin:$PATH"

# Installer uv
COPY --from=ghcr.io/astral-sh/uv:0.9.4 /uv /uvx /usr/local/bin/

WORKDIR /app

COPY pyproject.toml ./
COPY uv.lock ./

# Installer les dépendances avec un cache persistant entre les builds
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project
#RUN uv sync --no-dev --no-install-project




RUN apt-get update && \
    apt-get install -y --no-install-recommends bash && \
    rm -rf /var/lib/apt/lists/*

# TERMINAL Installer Pyttyd dans l'environnement uv
# RUN uv pip install pyttyd

WORKDIR /workspace

EXPOSE 8101 8102       
# TERMINAL 8106



#TERMINAL CMD ["bash", "-c", "pyttyd init --force --username $TERMINAL_USER --password \"$TERMINAL_PASSWORD\" && pyttyd config set host 0.0.0.0 && pyttyd config set port 8106 && pyttyd config set cwd /workspace && pyttyd config set shell /bin/bash && pyttyd & exec jupyter lab --ip=0.0.0.0 --port=8101 --no-browser --allow-root --ServerApp.root_dir=/workspace"]

CMD ["jupyter", "lab", "--ip=0.0.0.0", "--port=8101", "--no-browser", "--allow-root", "--ServerApp.root_dir=/workspace"]
