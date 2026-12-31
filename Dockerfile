FROM python:3.11-slim
WORKDIR /service
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY scripts scripts
COPY data data
RUN python -m scripts.setup_models deberta minilm && mkdir -p /data && chown -R 1000:1000 /data /service
USER 1000
ENV CATALOGUE_DB=/data/catalogue.sqlite
EXPOSE 7860
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","7860"]
