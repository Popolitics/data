FROM kestra/kestra:v0.19.0

WORKDIR /app

ENV PYTHONPATH=/app
ENV DATA_ROOT=/data

COPY --chown=kestra:kestra flows/ /app/flows/
COPY --chown=kestra:kestra src/ /app/src/
COPY --chown=kestra:kestra job/ /app/job/
COPY --chown=kestra:kestra popolitics_lib/ /app/popolitics_lib/

USER kestra
