# Slim multi-stage build for the ForgetfulMe Crawl4AI service.
#
# Upstream is unclecode/crawl4ai v0.9.4 (see upstream-source.json). That image
# is "batteries included": a full compiler toolchain, Redis, GTK/browser
# libraries, duplicate Playwright browser caches and, at build time, core dumps
# all live in the final filesystem. This build keeps the same runtime contract
# (supervisord + loopback Redis + gunicorn/Uvicorn on 11235 + vendored server
# code) while only shipping what the service actually executes.
#
# Dependency pins mirror the previous derived image:
#   crawl4ai==0.9.4, anyio==4.14.2, nltk==3.10.3, PyJWT==2.14.0,
#   urllib3==2.8.0, chardet==5.2.0, supervisor==4.3.0 + server-requirements.txt

ARG PYTHON_IMAGE=python:3.12-slim-bookworm

########## build stage: resolve/compile Python dependencies ##########
FROM ${PYTHON_IMAGE} AS wheels

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY server-requirements.txt /tmp/server-requirements.txt

RUN python -m pip install --no-cache-dir \
        'crawl4ai==0.9.4' \
        'anyio==4.14.2' \
        'nltk==3.10.3' \
        'PyJWT==2.14.0' \
        'urllib3==2.8.0' \
        'chardet==5.2.0' \
        'supervisor==4.3.0' \
        'playwright==1.58.0' \
        'patchright==1.58.2' \
    && python -m pip install --no-cache-dir -r /tmp/server-requirements.txt \
    && python -m pip check

########## runtime stage ##########
FROM ${PYTHON_IMAGE}

ENV PYTHONUNBUFFERED=1 \
    PYTHON_ENV=production \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

# Redis is consumed in-container by supervisord; redis-cli is used by the
# upstream healthcheck. Browser/GTK runtime libraries arrive with
# `playwright install-deps` below.
RUN apt-get update \
    && apt-get install -y --no-install-recommends redis-server redis-tools \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -r appuser \
    && useradd --no-log-init -r -g appuser -m appuser \
    && mkdir -p /var/lib/redis /var/log/redis /var/lib/crawl4ai/outputs /ms-playwright \
    && chown -R appuser:appuser /var/lib/redis /var/log/redis /var/lib/crawl4ai /ms-playwright \
    && chmod 700 /var/lib/crawl4ai/outputs

# Python packages from the build stage (no compiler in the final image).
COPY --from=wheels /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=wheels /usr/local/bin/gunicorn /usr/local/bin/gunicorn
COPY --from=wheels /usr/local/bin/supervisord /usr/local/bin/supervisord

# Playwright 1.58.0 and patchright 1.58.2 share Chromium revision 1208, so a
# single headless-shell install serves both engines (crawl4ai's undetected mode
# uses patchright; everything else uses playwright). Server config is headless.
RUN python -m playwright install-deps chromium \
    && python -m playwright install --only-shell chromium \
    && chown -R appuser:appuser /ms-playwright \
    && rm -rf /root/.cache/ms-playwright

# Application code: only the vendored upstream server is served at runtime.
# /app is root-owned and read-only to the runtime user (same posture as before).
COPY upstream-server/ /app/
RUN python -c "from pathlib import Path; p=Path('/app/auth.py'); s=p.read_text(); old='jwt.decode(token, SECRET_KEY, algorithms=_ALGORITHMS)'; assert s.count(old)==1; p.write_text(s.replace(old, 'jwt.decode(token, SECRET_KEY, algorithms=_ALGORITHMS, options={\"require\": [\"exp\"]})'))" \
    && chmod +x /app/entrypoint.sh \
    && chown -R root:root /app \
    && chmod -R a-w /app

WORKDIR /app
USER appuser

ENTRYPOINT ["/app/entrypoint.sh"]
CMD []
