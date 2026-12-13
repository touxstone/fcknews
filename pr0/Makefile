PYTHON ?= python3

.PHONY: check test freeze query record

check: test

test:
	$(PYTHON) -m unittest discover -v

freeze:
	$(PYTHON) scripts/freeze.py

query:
	$(PYTHON) scripts/query.py --table 24077 --series IPC290751

record:
	$(PYTHON) scripts/record.py
