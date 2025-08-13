ARG PYTHON_DEV_IMAGE=python:alpine
ARG PYTHON_IMAGE=python:alpine

FROM ${PYTHON_DEV_IMAGE} AS builder
WORKDIR /app
COPY pyproject.toml ./
RUN python3 -m venv .venv \
  && /app/.venv/bin/pip install .

FROM ${PYTHON_IMAGE}
WORKDIR /app
COPY --from=builder /app/.venv .venv
COPY src src
COPY prompts prompts
RUN adduser -D -u 1000 appuser \
  && chown -R appuser:appuser /app \
  && apk add --no-cache tzdata
USER appuser
ENV PATH="/app/.venv/bin:$PATH"
ENTRYPOINT ["python", "src/main.py"]
