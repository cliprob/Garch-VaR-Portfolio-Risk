FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        make \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
COPY requirements-lock.txt* ./

RUN python -m pip install --upgrade pip \
    && if [ -f requirements-lock.txt ]; then \
         python -m pip install -r requirements-lock.txt; \
       else \
         python -m pip install -r requirements.txt; \
       fi

COPY . .

CMD ["make", "check"]
