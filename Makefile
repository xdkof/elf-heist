PYTHON ?= .venv/bin/python

.PHONY: test local build

test:
	@for t in tests/test_*.py; do echo $$t; env -u MODEL -u TABLE $(PYTHON) $$t || exit 1; done

local:
	$(PYTHON) -m backend.local

build:
	./infra/build.sh
