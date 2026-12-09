.PHONY: all data test
all: data test      # the one command: `make`
data:
	PYTHONPATH=src python -m matcher.data_gen --seed 42 --out data/synthetic
test:
	python -m pytest -q
