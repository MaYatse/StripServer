FROM python:3.12-slim AS sandbox-build

WORKDIR /build
RUN pip install --no-cache-dir componentize-py==0.19.3
COPY sandbox/ ./
RUN componentize-py -d command.wit -w command componentize guest -o /plugin.wasm
ARG TARGETARCH
RUN python install_wasmtime.py "$TARGETARCH"
RUN case "$TARGETARCH" in amd64) arch=x86_64 ;; arm64) arch=aarch64 ;; esac \
    && /wasmtime compile --target "$arch-unknown-linux-gnu" -o /plugin.cwasm /plugin.wasm

FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=sandbox-build /plugin.cwasm /opt/stripserver/plugin.cwasm
COPY --from=sandbox-build /wasmtime /usr/local/bin/wasmtime
ENV STRIP_PYTHON_COMPONENT=/opt/stripserver/plugin.cwasm

EXPOSE 5000
CMD ["python", "app.py"]
