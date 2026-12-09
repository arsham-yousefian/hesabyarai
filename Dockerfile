FROM postgres:16-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENV PATH="/opt/hesabyar/bin:${PATH}"
WORKDIR /srv/hesabyar
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv ca-certificates \
    && rm -rf /var/lib/apt/lists/* && python3 -m venv /opt/hesabyar
COPY pyproject.toml ./
COPY app/ app/
COPY migrations/ migrations/
COPY alembic.ini ./
RUN pip install --no-cache-dir .
USER postgres
ENTRYPOINT []
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--no-access-log"]
