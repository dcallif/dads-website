FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client util-linux \
    && rm -rf /var/lib/apt/lists/* \
    && addgroup --system app && adduser --system --ingroup app app \
    && mkdir -p /home/app \
    && chown app:app /home/app

# Gunicorn's control socket lives under HOME. Giving the app user a writable
# home avoids a permission error when it starts as non-root.
ENV HOME=/home/app

COPY server/requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY --chown=app:app server/ .
COPY --chown=app:app assets/ /assets/

RUN mkdir -p /app/staticfiles /app/media /app/backups \
    && chown -R app:app /app/staticfiles /app/media /app/backups

# The entrypoint starts as root only long enough to repair ownership of a
# freshly mounted Render disk, then drops to the non-root app user.
USER root
EXPOSE 8000

CMD ["sh", "entrypoint.sh"]
