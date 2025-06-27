#!/bin/bash
if [ -z "$MODEL_NAME" ]; then
  echo "Error: MODEL_NAME environment variable is not set."
  exit 1
fi
echo "Starting Ollama server..."
ollama serve &
SERVE_PID=$!
echo "Waiting for Ollama server to be active..."
sleep 10
echo "Pulling model $MODEL_NAME..."
ollama pull "$MODEL_NAME"
echo "Model pulled successfully!"
ollama run "$MODEL_NAME"
wait $SERVE_PID