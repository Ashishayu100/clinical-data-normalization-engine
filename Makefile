.PHONY: install dev test lint run-api run-ui docker-up docker-down clean

install:
	pip install -r requirements.txt
	python -m spacy download en_core_web_sm

dev:
	pip install -e ".[all]"
	python -m spacy download en_core_web_sm

test:
	pytest tests/ -v --tb=short

test-cov:
	pytest tests/ -v --cov=app --cov-report=term-missing --cov-report=html

lint:
	ruff check app/ tests/
	ruff format --check app/ tests/

format:
	ruff format app/ tests/

run-api:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run-ui:
	streamlit run streamlit_app.py --server.port 8501

run: ## Run both API and UI
	@echo "Starting API server..."
	uvicorn app.main:app --reload --port 8000 &
	@echo "Starting Streamlit UI..."
	streamlit run streamlit_app.py --server.port 8501

docker-up:
	docker-compose up --build -d

docker-down:
	docker-compose down

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	rm -rf htmlcov/ .coverage dist/ build/ *.egg-info

demo:
	@echo "Running demo pipeline on sample data..."
	python -m demo.run_demo
