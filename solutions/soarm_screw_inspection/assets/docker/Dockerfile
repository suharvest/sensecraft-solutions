# The JetPack 6.1 container already supplies CUDA 12.6 and TensorRT 10.3.
# The tested host BSP version is checked independently in the deployment.
ARG BASE_IMAGE=nvcr.io/nvidia/l4t-jetpack:r36.4.0
FROM ${BASE_IMAGE}

ARG PREINSTALLED_RUNTIME=0
ENV DEBIAN_FRONTEND=noninteractive     PATH=/opt/venv/bin:$PATH     PYTHONDONTWRITEBYTECODE=1     PYTHONUNBUFFERED=1     OPENBLAS_NUM_THREADS=2     OMP_NUM_THREADS=2     YOLO_AUTOINSTALL=False     MPLCONFIGDIR=/tmp/soarm-matplotlib
RUN --mount=type=bind,source=wheels,target=/wheels \
    --mount=type=bind,source=requirements.lock,target=/requirements.lock \
    if [ "$PREINSTALLED_RUNTIME" = 0 ]; then \
      apt-get -o Acquire::Retries=2 update && \
      apt-get install -y --no-install-recommends python3-venv libgl1 libglib2.0-0 libopenblas0-pthread && \
      rm -rf /var/lib/apt/lists/* && \
      python3 -m venv --system-site-packages /opt/venv && \
      python -m pip install --no-index --find-links=/wheels --require-hashes --no-deps -r /requirements.lock; \
    else test -x /opt/venv/bin/python; fi

COPY station/ /opt/soarm/station/
COPY runtime/ /opt/soarm/runtime/
RUN for path in trial work pilot v5; do ln -s "/opt/soarm/station/$path" "/$path"; done \
 && useradd --system --uid 10001 --create-home soarm \
 && mkdir -p /var/lib/soarm/config /var/lib/soarm/inspection \
 && chown soarm:soarm /var/lib/soarm/config /var/lib/soarm/inspection \
 && chmod 0700 /var/lib/soarm/config /var/lib/soarm/inspection
ENV HOME=/home/soarm
USER soarm
WORKDIR /opt/soarm
EXPOSE 18848 18850
ENTRYPOINT ["/opt/venv/bin/python", "/opt/soarm/runtime/entrypoint.py"]
