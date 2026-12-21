SHELL := /bin/bash
UV ?= uv
STACK ?= solarsense
REGION ?= $(AWS_REGION)

.PHONY: dev-api dev-web test test-backend test-frontend e2e lint build-web build deploy upload-web smoke integration

dev-api:
	cd backend && $(UV) run uvicorn app.main:app --reload --port 8000

dev-web:
	cd frontend && npm run dev

test: test-backend test-frontend

test-backend:
	cd backend && $(UV) run ruff check . && $(UV) run pytest -q

test-frontend:
	cd frontend && npm run typecheck && npm test

e2e:
	cd frontend && npx playwright test

integration:
	cd backend && $(UV) run pytest -q -m integration

build-web:
	cd frontend && npm run build

build:
	sam build --template-file infra/template.yaml

# Confirm the AWS account and region before running this target.
deploy: build
	sam deploy --stack-name $(STACK) --region $(REGION) --capabilities CAPABILITY_IAM \
	  --resolve-image-repos --resolve-s3 --guided

upload-web:
	@API_URL=$$(aws cloudformation describe-stacks --stack-name $(STACK) --region $(REGION) \
	  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text); \
	BUCKET=$$(aws cloudformation describe-stacks --stack-name $(STACK) --region $(REGION) \
	  --query "Stacks[0].Outputs[?OutputKey=='WebBucketName'].OutputValue" --output text); \
	DIST=$$(aws cloudformation describe-stacks --stack-name $(STACK) --region $(REGION) \
	  --query "Stacks[0].Outputs[?OutputKey=='DistributionId'].OutputValue" --output text); \
	cd frontend && VITE_API_URL=$$API_URL npm run build && \
	aws s3 sync dist "s3://$$BUCKET" --delete && \
	aws cloudfront create-invalidation --distribution-id $$DIST --paths "/*" >/dev/null && echo "uploaded"

smoke:
	STACK=$(STACK) REGION=$(REGION) ./scripts/smoke.sh
