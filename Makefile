PY ?= .venv/bin/python
NODE ?= node

.PHONY: setup test check run

setup:
	python3 -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r backend/requirements.txt

test:
	$(PY) -m unittest discover -s backend/tests -v
	$(PY) -m unittest discover -s frontend/tests -v
	$(NODE) --test frontend/tests/api-client.test.mjs
	$(NODE) --test worker/lib/ai.test.mjs
	$(NODE) --test worker/lib/api.test.mjs

check:
	$(PY) scripts/check_first_party_lines.py
	$(PY) scripts/check_no_secrets.py

run:
	$(PY) server.py