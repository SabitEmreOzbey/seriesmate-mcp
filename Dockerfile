FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    SERIESMATE_DATA_DIR=/data SERIESMATE_TRANSPORT=streamable-http \
    SERIESMATE_HTTP_AUTH=demo SERIESMATE_HOST=0.0.0.0
WORKDIR /app
COPY pyproject.toml readme.md ./
COPY src ./src
COPY fixtures ./fixtures
RUN pip install --no-cache-dir . \
    && useradd --uid 10001 --create-home seriesmate \
    && mkdir -p /data && chown seriesmate:seriesmate /data
USER seriesmate
VOLUME /data
EXPOSE 8000
ENTRYPOINT ["seriesmate-mcp"]
