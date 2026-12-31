FROM docker.io/library/python:3.14-slim@sha256:8548aabd3961a19911cca28aabb3791b9301a018a99af27e5105b49db1b15b12

RUN pip install --no-cache-dir ruff==0.17.8

COPY lint-python.sh /usr/local/bin/lint-python

WORKDIR /workspace
ENTRYPOINT ["/bin/sh", "/usr/local/bin/lint-python"]
