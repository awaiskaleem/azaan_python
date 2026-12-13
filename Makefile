PYTHON ?= pipenv run python
PRAYER ?= Zuhr
# Commands that play sound run as root with the pipenv Python, exactly like startup.sh,
# so audio goes straight to the sound card (as a normal user it would go through
# PulseAudio, which has its own mute and may be routed to HDMI).
PLAY_PYTHON ?= sudo $$(pipenv --py)

.PHONY: help setup run volume test-azaan usb-on usb-off sync config deploy-setup deploy-config

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  make %-14s %s\n", $$1, $$2}'

setup: ## One-time per Pi: install system audio libraries and Python packages
	sudo apt-get update
	sudo apt-get install -y libsdl2-2.0-0 libsdl2-mixer-2.0-0 libsdl2-image-2.0-0 libsdl2-ttf-2.0-0 libportmidi0 uhubctl
	pipenv install
	@$(PYTHON) -c "import pygame.mixer" && echo "Setup OK: audio libraries available"

run: ## Start the scheduler in the foreground
	$(PLAY_PYTHON) azaan.py

volume: ## Show volume, or set it with LEVEL=1-100
	@$(PYTHON) cli.py volume $(LEVEL)

test-azaan: ## Play a call now (PRAYER=Fajr|Sunrise|Zuhr|Asr|Maghrib|Isha|qadha)
	@$(PLAY_PYTHON) cli.py test $(PRAYER)

usb-on: ## Power the USB ports on (speaker, keyboard, mouse) until the next sound ends
	@$(PLAY_PYTHON) cli.py usb on

usb-off: ## Power the USB ports off
	@$(PLAY_PYTHON) cli.py usb off

sync: ## Fetch today's prayer times now
	@$(PYTHON) cli.py sync

config: ## Show the volume/mute config the Pi reads from S3
	@$(PYTHON) cli.py config

deploy-setup: ## One-time: create the S3 bucket for the config (needs AWS credentials)
	@./deploy/setup.sh

deploy-config: ## Upload deploy/config.json to S3 (needs AWS credentials)
	@./deploy/upload.sh
