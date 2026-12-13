PYTHON ?= pipenv run python
PRAYER ?= Zuhr

.PHONY: help run volume test-azaan sync

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  make %-12s %s\n", $$1, $$2}'

run: ## Start the scheduler in the foreground
	$(PYTHON) azaan.py

volume: ## Show volume, or set it with LEVEL=1-100
	@$(PYTHON) cli.py volume $(LEVEL)

test-azaan: ## Play a call now (PRAYER=Fajr|Sunrise|Zuhr|Asr|Maghrib|Isha|qadha)
	@$(PYTHON) cli.py test $(PRAYER)

sync: ## Fetch today's prayer times now
	@$(PYTHON) cli.py sync
