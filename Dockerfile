# Imagen de producción del SCM (#61, D20: infraestructura como código).
# Una sola imagen sirve la API, los WebSockets, los estáticos y la PWA con Uvicorn (ASGI).
# Construir:  docker build -t scm .
# Probar:     docker run --rm -p 8080:8080 --env-file .env.prod scm   (variables en backend/config/settings/prod.py)

# 1) Compilar el front
FROM node:22-alpine AS front
WORKDIR /front
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) Django
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod
WORKDIR /app/backend
RUN useradd --create-home --uid 1000 scm
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=front /front/dist /app/frontend/dist
# collectstatic no toca la base: las variables son de mentira y solo existen durante este paso
RUN DJANGO_SECRET_KEY=solo-para-construir DATABASE_URL=sqlite:///:memory: DJANGO_ALLOWED_HOSTS=localhost \
    python manage.py collectstatic --noinput \
    && chown -R scm:scm /app
USER scm
EXPOSE 8080
# 2 procesos: el pico es la sincronización de la tarde; Valkey reparte los avisos entre los dos (D22)
# Uvicorn no lee X-Forwarded-For: su primer valor lo escribe el cliente (AUD-61). La IP sale de SCM_CABECERA_IP, y que la
# petición llegó por HTTPS lo lee Django (SECURE_PROXY_SSL_HEADER)
# Las conexiones quietas se cierran a los 75 s, después de quien esté delante (los balanceadores suelen cortar a los 60).
# Con los 5 s de fábrica, una petición podía llegar justo cuando la app cerraba y fallar (AUD-82)
CMD ["uvicorn", "config.asgi:application", "--host", "0.0.0.0", "--port", "8080", "--workers", "2", "--no-proxy-headers", \
     "--timeout-keep-alive", "75"]
