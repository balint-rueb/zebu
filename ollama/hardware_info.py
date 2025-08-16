# info_api.py
import subprocess
from fastapi import FastAPI

app = FastAPI()

def run_command(command):
    """Executes a shell command and returns its output or an error."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        return f"Error: {e.stderr.strip()}"

@app.get('/hardware-info')
def get_hardware_info():
    """Endpoint to gather and return hardware information."""
    info = {
        'cpu_info': run_command('lscpu'),
        'memory_info': run_command('free -m'),
        'gpu_info': run_command('nvidia-smi'),
    }
    return info