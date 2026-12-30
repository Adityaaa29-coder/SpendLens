FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY data/ data/
COPY --from=frontend /build/dist frontend/dist/
EXPOSE 8000
RUN useradd --system --create-home spendlens && chown spendlens /app/data
USER spendlens
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
CMD ["sh","-c","exec python -m uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
