import platform
import psutil
import cpuinfo
import GPUtil
import os

USE_GPU = os.getenv("USE_GPU")
def get_current_hardware_info():
    """Gathers comprehensive hardware information from the current system."""
    hardware_data = {}

    # CPU Information
    cpu_info = cpuinfo.get_cpu_info()
    hardware_data['cpu_type'] = cpu_info.get('brand_raw', 'Unknown CPU')
    hardware_data['cpu_cores'] = psutil.cpu_count(logical=False) # Physical cores
    hardware_data['cpu_architecture'] = platform.machine() # e.g., 'x86_64', 'arm64'

    # Memory Information
    virtual_memory = psutil.virtual_memory()
    hardware_data['physical_ram_mb'] = round(virtual_memory.total / (1024 * 1024)) # Convert bytes to MB

    # GPU Information
    if USE_GPU:
        gpus = GPUtil.getGPUs()
        if gpus:
            # Assuming you want to capture details of the first GPU or aggregate
            #gpu = gpus[0]
            #hardware_data['gpu_model'] = gpu.name
            #hardware_data['gpu_vram_gb'] = round(gpu.memoryTotal / 1024) # Convert MB to GB
            #hardware_data['gpu_count'] = len(gpus)
            ## Getting CUDA/ROCm version and driver version can be more involved.
            # Often requires parsing output of `nvidia-smi` or `rocminfo`.
            # For simplicity, Ill leave this blank for now.
            pass
        else:
            hardware_data['gpu_model'] = None
            hardware_data['gpu_vram_gb'] = 0
            hardware_data['gpu_count'] = 0
            hardware_data['cuda_version'] = None
            hardware_data['rocm_version'] = None
            hardware_data['gpu_driver_version'] = None
    else:
        hardware_data['gpu_model'] = None
        hardware_data['gpu_vram_gb'] = 0
        hardware_data['gpu_count'] = 0
        hardware_data['cuda_version'] = None
        hardware_data['rocm_version'] = None
        hardware_data['gpu_driver_version'] = None

    return hardware_data