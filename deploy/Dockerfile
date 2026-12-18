FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build && npm run check:bundle

FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN grep -v "^xgboost==" requirements.txt >runtime.txt && pip install --no-cache-dir -r runtime.txt 'google-auth>=2.40,<3' && pip install --no-deps --no-cache-dir "$(grep ^xgboost== requirements.txt)"
COPY src/ src/
COPY configs/ configs/
COPY android/app/src/main/assets/ecg_model.json artifacts/ecg/ecg_model.json
COPY android/app/src/main/assets/survival_model.json artifacts/survival_models/export_heart_office.json
COPY --from=web /web/dist frontend/dist
ENV PYTHONPATH=/app/src OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN mkdir -p logs data reports && chown 10001 logs data reports
USER 10001
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','10000')+'/api/health',timeout=4)"
CMD ["sh","-c","exec uvicorn heartguard.api.production:production --factory --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --no-access-log"]
