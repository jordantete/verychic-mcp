FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY verychic_mcp ./verychic_mcp
RUN pip install --no-cache-dir .

# Static assets served by the landing page (demo video + poster) with the right
# Content-Type. The CMD runs from /app, where assets.py resolves ./assets.
# The heavy GIF is excluded via .dockerignore (README-only, served from raw).
COPY assets ./assets

ENV PORT=8000
# Tools run in worker threads; glibc gives concurrent threads their own malloc arena,
# and each one kept a search's ~14 MB peak for good, until the machine ran out of memory.
ENV MALLOC_ARENA_MAX=1
EXPOSE 8000

# Transport HTTP distant ; l'hébergeur fournit $PORT.
CMD ["sh", "-c", "verychic-mcp --transport streamable-http --host 0.0.0.0 --port ${PORT:-8000}"]
