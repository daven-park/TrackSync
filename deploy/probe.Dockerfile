# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.9.18@sha256:5713fa8217f92b80223bc83aac7db36ec80a84437dbc0d04bbc659cae030d8c9 AS uv
FROM node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS node
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    uv pip install --system --no-cache yt-dlp==2026.8.19 yt-dlp-ejs==0.8.0 \
    && node --version && python -c "import yt_dlp_ejs"
COPY probe_youtube.py /probe_youtube.py
USER 10001:10001
ENTRYPOINT ["python", "/probe_youtube.py"]
