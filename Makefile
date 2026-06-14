# Convenience wrappers around the plain commands in the README (Execution PRD section 20).
# No Docker by design (section 2.4) -- just pip, npm, uvicorn.

.PHONY: setup backend frontend test reliability validate-data fixtures reset

setup:            ## install backend + frontend deps
	pip install -r requirements.txt
	cd frontend && npm install

backend:          ## run the API (seeds + indexes on first boot)
	uvicorn app.main:app --port 8000 --reload

frontend:         ## run the React dev server on :3000
	cd frontend && npm run dev

test:             ## run backend unit + integration tests
	pytest -q

reliability:      ## NFR-07 harness: V1 failure reproducibility over N runs
	python -m scripts.reliability_harness

validate-data:    ## dataset integrity checks (section 8.7)
	python scripts/validate_dataset.py

fixtures:         ## record LLM responses for offline replay mode (needs a live key)
	python -m scripts.generate_fixtures

reset:            ## wipe and rebuild local state (delete var/, re-seed on next boot)
	rm -rf var/
