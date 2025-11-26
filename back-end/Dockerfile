FROM python:3.12-slim-bookworm
#matches the python version in the dev container but is slim, as we dont need some of the dev tools provided in the dev container image (such as git, ysh, etc)

# Set working directory
WORKDIR /app

# Copies all code including requirements.txt
# to the /app directory in the container
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .
#starts fastapi server
CMD ["fastapi", "dev", "src/main.py", "--host", "0.0.0.0", "--port", "8000"]

CMD ["sh", "-c", "alembic upgrade head && uvicorn src.main:app --host 0.0.0.0 --port 8000"]