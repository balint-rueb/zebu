#!/bin/bash

# Start the original Ollama server in the background
/bin/ollama serve &

# Start our info API in the foreground
exec fastapi run hardware_info.py