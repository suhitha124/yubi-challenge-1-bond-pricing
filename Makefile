.PHONY: run test docker
run:            ## end-to-end demo + benchmark on seeded data (~40 s)
	PYTHONPATH=src python3 -m bondengine
test:
	python3 -m pytest -q
docker:
	docker build -t yubi-bond . && docker run --rm yubi-bond
