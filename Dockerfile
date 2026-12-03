FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    CUTOUT_BIND_HOST=0.0.0.0 \
    CUTOUT_ENABLE_DETAIL=0 \
    CUTOUT_INDEXING=0

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements.hosting.txt ./
RUN python -m pip install --no-cache-dir -r requirements.hosting.txt

COPY hosted_server.py server.py engine.py image_input.py reconcile.py setup_model.py http_encoding.py export_png.py ./
COPY static/ ./static/

# Download and verify model size plus SHA-256 at build time, never per upload.
# setup_model.py --model detail also installs the required compact support model.
ARG INCLUDE_DETAIL=0
RUN case "$INCLUDE_DETAIL" in \
      0) python setup_model.py --model fast ;; \
      1) python setup_model.py --model detail ;; \
      *) echo "INCLUDE_DETAIL must be 0 or 1" >&2; exit 1 ;; \
    esac \
    && groupadd --gid 10001 cutout \
    && useradd --uid 10001 --gid cutout --no-create-home --shell /usr/sbin/nologin cutout \
    && chmod -R a=rX /app

USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import os,urllib.request,urllib.parse; p=os.environ.get('PORT','8080'); o=os.environ.get('CUTOUT_PUBLIC_ORIGIN','http://127.0.0.1:'+p); r=urllib.request.Request('http://127.0.0.1:'+p+'/healthz',headers={'Host':urllib.parse.urlsplit(o).netloc}); urllib.request.urlopen(r,timeout=4).read()"
CMD ["python", "hosted_server.py"]
