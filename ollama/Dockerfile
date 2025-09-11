# Start from the official Ollama image
FROM ollama/ollama:latest

# Ensure all packages are updated to their latest versions to reduce vulnerabilities
RUN apt-get update && apt-get upgrade -y

WORKDIR /app

# Install Python, pip, and Flask
RUN apt-get update && \
    apt-get install -y python3 python3-pip && \
    pip3 install fastapi[standard] && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Copy api into image
COPY hardware_info.py .

# Copy a startup script
COPY start-up.sh .
RUN chmod +x start-up.sh

# The entrypoint will now be our custom startup script
ENTRYPOINT ["/app/start-up.sh"]