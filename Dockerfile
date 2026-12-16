# syntax=docker/dockerfile:1.7

FROM python:3.11-slim AS builder

WORKDIR /src

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN python -m pip install --disable-pip-version-check --no-cache-dir build \
    && python -m build --wheel --outdir /dist


FROM python:3.11-slim

ARG DOEXEC_VERSION=0.4.0

LABEL org.opencontainers.image.title="docexec" \
      org.opencontainers.image.description="Run documented commands as CI tests" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.source="https://github.com/emmy470/docexec" \
      org.opencontainers.image.url="https://github.com/emmy470/docexec" \
      org.opencontainers.image.version="${DOEXEC_VERSION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/docexec

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash ca-certificates git passwd \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 docexec \
    && useradd --uid 10001 --gid 10001 --create-home --home-dir /home/docexec docexec \
    && install -d -o docexec -g docexec /work

COPY --from=builder /dist/*.whl /tmp/

RUN python -m pip install --disable-pip-version-check /tmp/*.whl \
    && rm -f /tmp/*.whl

USER 10001:10001
WORKDIR /work

ENTRYPOINT ["docexec"]
CMD ["--help"]
