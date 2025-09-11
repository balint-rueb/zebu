#!/bin/bash
# Exit immediately if a command exits with a non-zero status.
set -e

# Check if the model name is provided
if [ -z "$MODEL_NAME" ]; then
  echo "Error: MODEL_NAME environment variable is not set."
  exit 1
fi

echo "Starting Ollama server in the background..."
ollama serve &

# Wait a few seconds to ensure the server is ready to accept commands
echo "Waiting for Ollama server to initialize..."
sleep 5

# Pull the model. This command will run in the foreground and exit when complete.
echo "Pulling model: $MODEL_NAME (this may take a while)..."
ollama pull "$MODEL_NAME"
echo "Model pull complete."

# Now, start the FastAPI server in the foreground.
# The 'exec' command replaces this script's process with the API server process.
echo "Starting FastAPI hardware_info server on port 9090..."
#use dev for now for hot reloading
exec fastapi dev hardware_info.py --host 0.0.0.0 --port 9090