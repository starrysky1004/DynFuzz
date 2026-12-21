PREFIX ?= /usr/local
DESTDIR ?=

.PHONY: all test install
all:
	./build.sh

test:
	python3 -m unittest discover -s tests -v
	./tests/smoke.sh
	DYNFUZZ_SMOKE_BACKEND=native ./tests/smoke.sh

install:
	./scripts/install.sh "$(PREFIX)" "$(DESTDIR)"
