# Load environment variables from .env file
include .env
export $(shell sed 's/=.*//' .env)


start: 
	docker-compose up -d
stop: 
	docker-compose down
build:
	docker-compose build 
logs:
	docker-compose logs -f
start-docker:
	sudo dockerd &
load-llm:
	docker exec llm bash -c "ollama pull $(MODEL_ID)"

	