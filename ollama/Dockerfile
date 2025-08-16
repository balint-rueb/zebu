# Start from the official Ollama image
FROM ollama/ollama

WORKDIR /app

RUN apt-get update && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*


COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy api into image
COPY hardware_info.py .

# Copy a startup script
COPY start-up.sh .
RUN chmod +x start-up.sh

# The entrypoint will now be our custom startup script
ENTRYPOINT ["start-up.sh"]