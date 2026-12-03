FROM python:3.12.16-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=0

WORKDIR /app

RUN groupadd --gid 10001 voxguard \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash voxguard

COPY requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.lock

COPY pyproject.toml README.md /app/
COPY src /app/src

RUN pip install --no-cache-dir --no-deps . \
    && mkdir -p /app/out \
    && chown -R voxguard:voxguard /app

USER voxguard

CMD ["python", "-m", "voxguard", "demo"]
