# Run from this checkout. Default target is side-effect free.
.DEFAULT_GOAL := help
COMPOSE = docker compose --env-file runtime/images.lock.env --profile runtime
PY = python3
ROLE ?= plan
LANE ?= plan
PROJECT ?= ./runtime/subjects
PROFILE ?= stack
NATIVE_ROOT ?= $(HOME)/.local/state/intent-workflow-v5

.PHONY: help container config doctor native-install optional-install native-doctor roles catalog status test
help:
	@printf '%s\n' 'make container       build the default Compose runtime' 'make config          validate/render Compose configuration' 'make doctor          offline container tool inventory' 'make native-install  install exact CLI versions into this kit only' 'make optional-install  install optional OMC/OMX CLI dependencies, no setup' 'make roles           inspect the role policy (no AI)' 'make catalog/status  inspect skills for PROJECT, PROFILE=stack|migration' 'make test            run deterministic tests'

container:
	$(COMPOSE) build

config:
	$(COMPOSE) config --quiet

doctor:
	$(COMPOSE) run --rm --no-deps -T offline doctor

native-install:
	npm ci --prefix runtime --ignore-scripts --omit=dev --no-audit --no-fund
	node runtime/node_modules/@anthropic-ai/claude-code/install.cjs
	runtime/node_modules/.bin/codex --version
	runtime/node_modules/.bin/claude --version

optional-install:
	npm ci --prefix runtime/optional --ignore-scripts --omit=dev --no-audit --no-fund
	@printf '%s\n' 'CLI dependencies only; review upstream setup, hooks, plugins and MCP separately.'

native-doctor:
	PATH="$(CURDIR)/runtime/node_modules/.bin:$$PATH" $(PY) runtime/launch.py doctor

roles:
	$(PY) runtime/launch.py roles

catalog:
	$(PY) scripts/tool_catalog.py plan --project "$(PROJECT)" --profile "$(PROFILE)"

status:
	$(PY) scripts/tool_catalog.py status --project "$(PROJECT)" --profile "$(PROFILE)"

test:
	$(PY) -m unittest discover -s tests -v
