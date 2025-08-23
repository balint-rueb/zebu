# info_api.py
import subprocess
import json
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
    
def calc_model_size(vram_mb):
    """Calculates the maximum model size based on VRAM."""
    gb = vram_mb/1024
    max_params = gb/2
    return round(max_params)

@app.get('/hardware-info')
def get_hardware_info():
    """Endpoint to gather and return hardware information."""
    cpu_info = json.loads(run_command('lscpu -J'))["lscpu"] # get CPU info in JSON format
    cpu_architecture = cpu_info[0]["data"]
    cpu_type = cpu_info[13]["data"]
    cpu_cores = cpu_info[4]["data"]
    cmd1 = """free -m | grep "Mem" | awk '{ print $2 }'""" #total RAM
    cmd2= """free -m | grep "Mem" | awk '{ print $7 }'""" #available RAM
    total_physical_ram = int(run_command(cmd1) ) # get physical RAM in MB
    available_physical_ram = int(run_command(cmd2))


    info = {
        'cpu_architecture': cpu_architecture,
        'cpu_cores': cpu_cores,
        'cpu_type': cpu_type,
        'total_physical_ram_mb': total_physical_ram,
        'available_physical_ram_mb': available_physical_ram,
        'recommendation': f'Recommended for models up to {calc_model_size(available_physical_ram)} billion parameters. For models much larger, expect performance degradation.'
    }
    return info

@app.get('/test')
def test_api():
    return "alive"