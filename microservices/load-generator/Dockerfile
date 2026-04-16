FROM python:3.11-slim
LABEL maintainer="sreenathbathula7@gmail.com" service="load-generator"
RUN groupadd -r appgroup && useradd -r -g appgroup -u 1000 appuser
WORKDIR /app
RUN pip install --no-cache-dir requests==2.31.0
COPY --chown=appuser:appgroup load_generator.py .
ENV PYTHONUNBUFFERED=1
USER appuser
CMD ["python", "load_generator.py"]
