FROM mcr.microsoft.com/devcontainers/python:3.12

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*
#install Ollama
RUN curl https://ollama.ai/install.sh | sh

# Ensure vscode user exists (common in devcontainer base images)
ARG USERNAME=vscode
ARG USER_UID=1000
ARG USER_GID=$USER_UID

# Create or update the vscode user (if not already done)
# Safely create group and user if they don't already exist
RUN groupadd --gid 1000 vscode 2>/dev/null || true && \
    id -u vscode &>/dev/null || useradd --uid 1000 --gid 1000 -m vscode && \
    apt-get update && \
    apt-get install -y sudo && \
    echo vscode ALL=\(root\) NOPASSWD:ALL > /etc/sudoers.d/vscode && \
    chmod 0440 /etc/sudoers.d/vscode


# Switch to vscode user
USER $USERNAME

# Create and set permissions for .ollama directory
RUN mkdir -p /home/$USERNAME/.ollama \
    && chown -R $USERNAME:$USERNAME /home/$USERNAME/.ollama

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Run the app
#CMD ["sh", "-c", "ollama serve & sleep 10 && ollama run llama3.2 && streamlit run app.py --server.port 8080"]