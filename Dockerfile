# Gateway image. Base pinned by digest (R-10.16); uv pinned exactly.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN pip install --no-cache-dir uv==0.13.1

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY migrations ./migrations
COPY configs ./configs
COPY scripts ./scripts
RUN uv sync --frozen --no-dev

RUN useradd --create-home --uid 10001 toolops \
    && mkdir -p /app/var \
    && chown -R toolops:toolops /app
USER toolops

EXPOSE 8080
# --frozen: never resolve or download at runtime (R-10.16).
CMD ["uv", "run", "--frozen", "toolops-serve"]
