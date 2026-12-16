# VibeCut hosted beta as a Linux container: the same thing .replit runs, for any other
# host and for running the hosted tests on Linux (design/specs/hosted-beta-audit.md).
#
#   docker build -t vibecut-hosted .
#   docker run --rm -p 8080:8080 -v vibecut-data:/data \
#     -e VIBECUT_SECRET=... -e VIBECUT_INVITE_CODES=... vibecut-hosted

FROM node:22-slim AS ui
WORKDIR /ui
COPY web/frontend/package.json web/frontend/package-lock.json ./
RUN npm ci
COPY web/frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
COPY web/requirements.txt web/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=ui /ui/dist web/frontend/dist
ENV VIBECUT_HOSTED=1 VIBECUT_PORT=8080 VIBECUT_DATA=/data PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8080
CMD ["python", "-m", "web.backend"]
