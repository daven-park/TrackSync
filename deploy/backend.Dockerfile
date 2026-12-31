# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.9.18@sha256:5713fa8217f92b80223bc83aac7db36ec80a84437dbc0d04bbc659cae030d8c9 AS uv
FROM node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS node
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 tracksync \
    && useradd --uid 10001 --gid 10001 --create-home tracksync

COPY --from=node /usr/local/bin/node /usr/local/bin/node
RUN node --version && echo "--js-runtimes node" > /etc/yt-dlp.conf

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --group ml --no-install-project
COPY README.md ./
COPY src ./src
RUN --mount=from=uv,source=/uv,target=/usr/local/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-default-groups --group ml --no-editable \
    && printf '%s\n' \
       'yt-dlp-ejs==0.9.0 --hash=sha256:26645e3c6ef8cf9fe1ecd99fbbc56c4e2571ee00d0e405bf042b8ceeed55659b' \
       'bgutil-ytdlp-pot-provider==2.0.2 --hash=sha256:4f488008d25a715837df79472aad06ea052d20e14ad3a02609bbb0fbd746b8be' \
       | uv pip install --require-hashes -r - \
    && .venv/bin/python -c "from importlib.metadata import version; assert version('yt-dlp') == '2026.12.12'; assert version('bgutil-ytdlp-pot-provider') == '2.0.2'; import yt_dlp_ejs, nnAudio, einops, omegaconf" \
    && rm -rf /app/src

RUN --mount=from=panns_artifacts,source=/,target=/artifacts,readonly \
    cd /artifacts \
    && printf '%s\n' \
       'dd3b4043a87d4ec13df8082c0fcfee3fb5084151808e47e060987a95eabdd142  Cnn14_DecisionLevelMax.pth' \
       'cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429  class_labels_indices.csv' \
       | sha256sum --strict --check \
    && install -d -m 0755 /home/tracksync/panns_data \
    && install -m 0444 Cnn14_DecisionLevelMax.pth class_labels_indices.csv /home/tracksync/panns_data/

ENV PATH=/app/.venv/bin:$PATH \
    HOME=/home/tracksync \
    PYTHONUNBUFFERED=1 \
    SETLISTER_SECURE_COOKIES=1 \
    SETLISTER_SEGMENT_CLASSIFIER=panns \
    SETLISTER_PANNS_CHECKPOINT=/home/tracksync/panns_data/Cnn14_DecisionLevelMax.pth \
    SETLISTER_LOG_LEVEL=INFO
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "setlister.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--root-path", "/api", "--proxy-headers", "--forwarded-allow-ips=*", "--no-access-log"]
