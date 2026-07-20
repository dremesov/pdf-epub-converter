FROM python:3.12-slim AS base

RUN apt-get update && apt-get install -y --no-install-recommends \
        pandoc \
        libglib2.0-0 \
        libsm6 \
        libxrender1 \
        libxext6 \
        libgl1 \
    && rm -rf /var/lib/apt/lists/*

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN pip install uv

WORKDIR /app

COPY pyproject.toml ./
RUN uv pip install --system marker-pdf[full]

COPY . .
RUN uv pip install --system .

ENV TORCH_DEVICE=cpu \
    PDF2EPUB_MODELS_DIR=/models

VOLUME ["/models"]

ENTRYPOINT ["pdf2epub"]
CMD ["--help"]
