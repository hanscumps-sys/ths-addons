ARG BUILD_FROM
FROM python:3.12-alpine
RUN pip install --no-cache-dir cryptography
WORKDIR /app
COPY ths_bewoner.py ths_melding.py ha_staat.py run.py /app/
CMD ["python3", "-u", "/app/run.py"]
