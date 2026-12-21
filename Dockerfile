FROM ubuntu:22.04@sha256:f8094bc50f643efc04935a4bc01e4050c7e117cfaefc6653c8215aa876f7762f
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git build-essential clang-11 llvm-11-dev llvm-11-tools binutils-gold cmake \
    libboost-graph-dev libboost-program-options-dev libboost-regex-dev python3-venv \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/dynfuzz
COPY requirements.txt ./
RUN python3 -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
ENV PATH="/opt/dynfuzz/.venv/bin:/usr/lib/llvm-11/bin:${PATH}" \
    DYNFUZZ=/opt/dynfuzz LLVM_CONFIG=llvm-config-11
COPY . .
RUN ./build.sh && useradd --uid 10001 --create-home dynfuzz
USER 10001:10001
CMD ["bash"]
