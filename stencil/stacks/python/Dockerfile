FROM docker.io/library/python:3.14-slim@sha256:8548aabd3961a19911cca28aabb3791b9301a018a99af27e5105b49db1b15b12

# Installed at BUILD time at pinned versions; the grading run has no network.
RUN pip install --no-cache-dir gunicorn==27.0.1 flask==3.1.3

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--reload", "app:app"]
