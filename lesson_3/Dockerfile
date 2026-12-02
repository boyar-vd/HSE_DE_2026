FROM python:3.11-slim
WORKDIR /app
# dbt debug и установка dbt-пакетов используют git.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY scripts /app/scripts
COPY dbt /app/dbt
ENV DBT_PROFILES_DIR=/app/dbt DBT_SEND_ANONYMOUS_USAGE_STATS=false PYTHONUNBUFFERED=1
WORKDIR /app/dbt
ENTRYPOINT []
CMD ["dbt", "--version"]
