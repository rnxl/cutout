# Host Cutout Bench

This package runs the existing Python image engine behind Flask and Waitress on
Windows or Linux. It is prepared for deployment; no hosting account, public
domain, TLS certificate, paid service, or deployment has been created.
`server.py` remains the separate local-only entrypoint on port 8765.

## Start the production entrypoint locally

Run these commands from this project folder in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.hosting.txt
.\.venv\Scripts\python.exe setup_model.py --model fast
.\.venv\Scripts\python.exe hosted_server.py
```

Open <http://127.0.0.1:8766/>. The hosted entrypoint uses server-processing copy
even during local testing. Its default binding is loopback, its canonical and
sitemap use that actual origin, and it blocks indexing. It does not use Flask's
development server or interactive debugger. Stop it with Ctrl+C.

To enable Fine detail, first install the larger verified model, then enable it:

```powershell
.\.venv\Scripts\python.exe setup_model.py --model detail
$env:CUTOUT_ENABLE_DETAIL = "1"
.\.venv\Scripts\python.exe hosted_server.py
```

## Build the container

Build from this directory on a machine with Docker installed:

```powershell
docker build -t cutout-bench:fast .
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges -p 127.0.0.1:8080:8080 cutout-bench:fast
```

Open <http://127.0.0.1:8080/>. This is a local container check. The image downloads
the compact model during the build and verifies its expected length and SHA-256
using `setup_model.py`. A Fine detail image includes both required models:

```powershell
docker build --build-arg INCLUDE_DETAIL=1 -t cutout-bench:detail .
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges -e CUTOUT_ENABLE_DETAIL=1 -p 127.0.0.1:8080:8080 cutout-bench:detail
```

The container runs as UID/GID 10001, has no privileged port, and needs no writable
upload directory or persistent volume. The build context uses an allowlist; it
excludes the local virtual environment, local model cache, test photos,
evaluation files, `.env` files, Git history, and other workspace content. A
container build has **not** been executed in this workspace because Docker is
unavailable here.

## Configure the public service

Choose a container host or a Linux/Windows server that can run this long-lived
CPU process. A static-only host cannot execute the image engine. Use one process
and one replica initially. Select the host/account and obtain its real HTTPS
address before setting the public origin. No public address is presumed.

| Environment variable | Value and behavior |
| --- | --- |
| `CUTOUT_PUBLIC_ORIGIN` | The actual public HTTPS origin, without a trailing slash, path, credentials, query, or fragment. For example, paste the origin assigned by the chosen host. Without it the app accepts only its loopback test authority. |
| `PORT` | Host-assigned internal port, 1–65535. Default 8766 outside Docker; Docker sets 8080. |
| `CUTOUT_BIND_HOST` | Defaults to loopback in local mode and `0.0.0.0` in public mode. Docker sets `0.0.0.0`. With a reverse proxy on the same machine, set `127.0.0.1` and block direct public access to this port. |
| `CUTOUT_ENABLE_DETAIL` | `0` by default. Set `1` only after including the larger model and providing sufficient RAM. |
| `CUTOUT_INDEXING` | `0` by default. Set `1` when the configured public origin is ready for indexing. `1` without an explicit public origin fails startup. |

For a manually managed server, set the actual origin without writing it into a
source file, then run the same entrypoint under the host's process supervisor:

```powershell
$env:CUTOUT_PUBLIC_ORIGIN = Read-Host "Paste the service's real HTTPS origin, without a trailing slash"
$env:CUTOUT_BIND_HOST = "127.0.0.1"
$env:PORT = "8766"
$env:CUTOUT_INDEXING = "0"
.\.venv\Scripts\python.exe hosted_server.py
```

For the built container behind an HTTPS ingress, supply that same real origin:

```powershell
$env:CUTOUT_PUBLIC_ORIGIN = Read-Host "Paste the service's real HTTPS origin, without a trailing slash"
docker run --rm --read-only --cap-drop=ALL --security-opt=no-new-privileges -p 127.0.0.1:8080:8080 -e CUTOUT_PUBLIC_ORIGIN -e CUTOUT_INDEXING=0 cutout-bench:fast
```

A managed container host should set these environment variables in its service
settings, route its HTTPS service to `PORT`, and use `/healthz` for its health
check. The ingress must preserve the public `Host` header. A host health checker
must also send that public `Host`; the supplied Docker health check does this.
Requests with an internal hostname, arbitrary hostname, or wrong port receive
400. No wildcard hostname or forwarded-header trust is enabled.

TLS terminates at the chosen host or reverse proxy. It must redirect public
HTTP traffic to HTTPS, enforce a 20 MiB request limit, allow image requests long
enough for the selected CPU/model, and avoid buffering image bodies to disk.
For nginx, preserve `Host` with `proxy_set_header Host $http_host`, use
`client_max_body_size 20m`, `proxy_request_buffering off`, and
`proxy_buffering off`; configure its HTTPS certificate and appropriate timeout
for the actual hostname. The application's configured HTTPS origin does not
create a certificate or verify the ingress's TLS configuration.

Set `CUTOUT_INDEXING=1` only after verifying the real public home, guide, and
404 behavior. Home and guide canonicals, sitemap locations, and robots sitemap
all derive from the configured origin. APIs, health responses, and errors stay
`noindex`. Indexing permission does not guarantee search engine inclusion.

## Capacity and photo handling

- Fast uses U²-NetP; Fine detail uses BiRefNet Lite plus the compact support
  model. Both execute on the host CPU, without a third-party inference service.
- The previous full Fine detail run peaked around **6 GiB** on the measured
  Windows machine. Provision at least **8 GiB RAM** as a starting point for
  that mode, then measure the chosen host with representative uploads. This is
  not a measured guarantee for another machine. Fast uses less memory; its
  production host capacity still needs measurement. No hosting price is assumed.
- Uploads are limited to **20 MiB** and **16 megapixels**. Only still PNG, JPEG,
  and WebP inputs are decoded. Results preserve displayed dimensions and are
  re-encoded as RGBA PNG without uploaded metadata.
- One inference may run at a time in each process. A competing request receives
  **429** with `Retry-After: 5`; clients can retry. Four web threads keep other
  small requests responsive. This is admission control, not a global queue.
- Waitress buffers request bodies before handing them to Flask. Its request
  limit matches Flask's limit, and buffer thresholds exceed the bounded upload
  and generated PNG sizes to avoid the default temporary-file spill. Sixteen
  accepted connections and pending outputs can still consume substantial RAM.
  The ingress must cap traffic and disable body logging or disk buffering too.
- Application upload and output processing uses memory. No photo database,
  upload directory, retention job, or analytics integration is added. Responses
  use `Cache-Control: no-store`; the application logs failure class names, not
  photo bytes, filenames, request bodies, or exception contents. A host's logs,
  proxy caches, crash dumps, or swap need the operator's own configuration.
- The public endpoint has no accounts or authentication. Same-origin checks
  prevent other browser sites from submitting images through a visitor's browser;
  they do not prevent direct HTTP clients from invoking it. Use the chosen
  ingress's rate limits and spending controls for a public launch.

The `/healthz` response checks the model files' recorded size and SHA-256 at
process startup. It reports `inference: "not_checked"`, and returns 503 for
missing/invalid model files. It does not allocate the model session or prove
that an inference will fit the available memory.

## Verify before launch

Local checks completed on December 3, 2026: all **17 hosted-server tests passed**
on Windows with Flask 3.1.3 and Waitress 3.0.2. The exact `hosted_server.py`
entrypoint was also started on `127.0.0.1:8766`; health, home/guide canonicals,
privacy wording, noindex defaults, robots, sitemap, actual 404, and invalid
Host/Origin rejection passed. A real Fast-model request returned a 168 × 112
RGBA PNG with the expected foreground and background alpha checks.
The combined local HTTP, hosted HTTP, compression and PNG export suite passed all 24 tests,
including lossless compression, encoding negotiation, accurate content lengths,
and preservation of hosted metadata after decompression.
All 37 project tests passed after adding the shared PNG exporter. It zeros RGB
in fully transparent pixels while preserving alpha and all visible pixels;
the application does not carry removed source colors in those exported pixels.
`pip check` reported no broken requirements. Docker and a public HTTPS ingress
have not been exercised.

```powershell
.\.venv\Scripts\python.exe -m unittest test_hosted_server -v
```

HTML, CSS, JavaScript, XML and other compressible text negotiate gzip; encoded
responses include `Vary: Accept-Encoding`. Image uploads and generated PNGs
are never transformed by text compression. The build includes `http_encoding.py`.

The tests cover actual 404s, canonicals and indexing, hosted privacy copy, host
and same-origin enforcement, options and byte limits, upload errors, busy and
recovery behavior, PNG contracts, and the real Waitress socket path. A synthetic
upload and generated PNG exceeding Waitress's usual disk-spool thresholds are
checked with temporary file creation disabled. The real engine is exercised with transparent input;
other inference tests use a small deterministic stand-in to avoid conflating
HTTP contract tests with model-quality evaluation.

After deployment, verify `/healthz`, home/guide canonical URLs, `robots.txt`,
`sitemap.xml`, a nonexistent page's HTTP 404 status, and an image from the public
editor. Test Fast and optional Fine detail with real photos and monitor memory,
latency, concurrent 429 behavior, and ingress request/response limits. Test the
public HTTPS boundary itself; passing local WSGI/HTTP tests does not establish
that a future ingress or container is configured correctly.

Official references: [Flask with Waitress](https://flask.palletsprojects.com/en/stable/deploying/waitress/),
[Flask host and upload configuration](https://flask.palletsprojects.com/en/stable/config/),
[Waitress buffer and request limits](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html).
