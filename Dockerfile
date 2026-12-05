FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY hydraevolution ./hydraevolution
RUN pip install --no-cache-dir '.[hydra]' && useradd --create-home --uid 10001 app && mkdir /data && chown app:app /data
USER app
WORKDIR /data
ENTRYPOINT ["hydra-evolution"]
CMD ["--help"]
