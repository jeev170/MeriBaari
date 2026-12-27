# Demo / CPU image. For real recognition build with:  docker build --build-arg ML=1 -t meribaari .
FROM python:3.12-slim
ARG ML=0
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt requirements-ml.txt ./
RUN if [ "$ML" = "1" ]; then pip install --no-cache-dir -r requirements-ml.txt; else pip install --no-cache-dir -r requirements.txt; fi
COPY app ./app
COPY results/graphs ./results/graphs
RUN useradd -m mb && mkdir -p /data && chown -R mb:mb /data
USER mb
ENV MERIBAARI_DATA=/data
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c 'import os,urllib.request; p=os.environ.get("PORT","8000"); urllib.request.urlopen("http://localhost:"+p+"/api/health")'
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
