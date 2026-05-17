FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    python -c "import requests,json; REGION={'IDN','MYS','TLS','PNG','BRN','PHL','AUS'}; d=requests.get('https://raw.githubusercontent.com/datasets/geo-countries/master/data/countries.geojson',timeout=60).json(); land=[f for f in d['features'] if f['properties'].get('ISO3166-1-Alpha-3') in REGION]; open('indonesia.geojson','w').write(json.dumps({'type':'FeatureCollection','features':land}))" && \
    adduser --disabled-password --gecos '' appuser && \
    mkdir -p /app/data /app/credentials && \
    chown appuser /app/data /app/credentials
COPY app/ ./app/
USER appuser
CMD ["python", "-m", "app.main"]
