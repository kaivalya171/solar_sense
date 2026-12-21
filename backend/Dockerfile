# Lambda container image for the SolarSense API.
# Build context is the repository root (the image needs backend/ and data/):
#   docker build -f backend/Dockerfile -t solarsense-api .
FROM public.ecr.aws/docker/library/python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /src
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv export --frozen --no-dev --no-hashes -o requirements.txt \
 && pip install --no-cache-dir --target /deps -r requirements.txt

FROM public.ecr.aws/docker/library/python:3.12-slim
# Lambda Web Adapter runs uvicorn behind the Lambda runtime API, supports response
# streaming for /chat, and forwards non-HTTP events (the hourly scheduler) to /events.
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.9.1 /lambda-adapter /opt/extensions/lambda-adapter
ENV PYTHONPATH=/var/task:/deps \
    PORT=8000 \
    AWS_LWA_PORT=8000 \
    AWS_LWA_READINESS_CHECK_PATH=/health \
    AWS_LWA_INVOKE_MODE=response_stream \
    AWS_LWA_PASS_THROUGH_PATH=/events \
    DATA_DIR=/var/task/data
COPY --from=build /deps /deps
WORKDIR /var/task
COPY backend/app ./app
COPY data ./data
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
