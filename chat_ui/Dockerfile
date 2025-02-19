# app/Dockerfile

FROM python:3.12

WORKDIR /app

COPY requirements.txt /app/requirements.txt



RUN apt-get update && apt-get install -y \
    iputils-ping \
    build-essential \
    curl \
    software-properties-common \
    git \
    && rm -rf /var/lib/apt/lists/*


ENV MODEL_ID=${MODEL_ID}
RUN pip3 install --no-cache-dir -r /app/requirements.txt

COPY gradio_app.py /app/gradio_app.py
COPY ../Chinook.db /app/Chinook.db

ENTRYPOINT ["python3", "gradio_app.py"]