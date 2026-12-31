FROM python:3.12.15-slim-bookworm@sha256:6a0e06f5ba0b373d051aabd3fffb9b873f27f9a2a3a14bcbe37dee6f0e3bbc70
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements-linux.lock ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-linux.lock
RUN groupadd --gid 1000 bblife && useradd --uid 1000 --gid 1000 --no-create-home bblife
COPY --chown=1000:1000 manage.py LICENSE.txt ./
COPY --chown=1000:1000 config/ config/
COPY --chown=1000:1000 core/ core/
COPY --chown=1000:1000 templates/ templates/
COPY --chown=1000:1000 static/ static/
COPY --chown=1000:1000 deploy/ deploy/
COPY --chown=1000:1000 scripts/extract_core_browser_backup.py scripts/backup_instance.py scripts/restore_instance.py scripts/
RUN mkdir staticfiles && chown 1000:1000 staticfiles
USER 1000:1000
RUN python -B deploy/collect_licenses.py
RUN DJANGO_SECRET_KEY=synthetic-static-build-only-not-a-runtime-secret DJANGO_DEBUG=0 python -B manage.py collectstatic --noinput --verbosity 0
ARG SOURCE_COMMIT
LABEL org.opencontainers.image.revision=$SOURCE_COMMIT \
      org.opencontainers.image.source="https://github.com/BBCjesus/BBLife"
EXPOSE 8441
CMD ["python", "-B", "deploy/start_server.py"]
