FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
RUN groupadd --system app && useradd --system --gid app app && install -d -m 0700 -o app -g app /var/lib/icpcms/evidence
COPY --chown=app:app . .
USER app
