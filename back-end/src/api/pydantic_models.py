from pydantic import BaseModel
from typing import Optional

class HardwareInfo(BaseModel):
    cpu_type: str
    cpu_architecture: str
    cpu_cores: int
    physical_ram_mb: int

class ModelParameters(BaseModel):
    temperature: float
    top_p: float
    top_k: int
    min_p: float
    tfs_z: float
    mirostat: int
    mirostat_tau: float
    mirostat_eta: float
    repeat_penalty: float
    repeat_last_n: int
    num_predict: int
    num_ctx: int
    seed: int
    stop: list[str] | None = None

class DescriptionGenConfig(BaseModel):
    model_name: str
    prompt_id: int
    hardware_info: HardwareInfo
    model_params: ModelParameters
    description_generation_method_id: int

class EmbeddingConfig(BaseModel):
    model_name: str
    config_id: int
    run: int


class SQLGenerationConfig(BaseModel):
    model_name: str
    prompt_id: int
    model_params: ModelParameters

class UserQuestion(BaseModel):
    question: str
    sql_gen_config_id: int
    question_id: Optional[int] = None


