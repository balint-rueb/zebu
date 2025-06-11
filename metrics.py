from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime
import json
import itertools
import psutils
import platform

#Class to hold hardware specifications
class HardwareData(BaseModel):
    cpu_model: str = Field(default_factory=lambda: platform.processor(), description="CPU model")
    cpu_cores: int = Field(default_factory=lambda: psutil.cpu_count(logical=True), description="Number of logical CPU cores")
    total_ram_mb: float = Field(default_factory=lambda: psutil.virtual_memory().total / 1024**2, description="Total RAM in MB")

#Class to hold sim scores for tables and columns
class SimilarityScore(BaseModel):
    entity_id: str = Field(..., description="Table or column identifier")
    score: float = Field(..., ge=0, le=1, description="similarity score")
    description: str = Field(..., description="Generated description")


class DescriptionGenerationMetrics(BaseModel):
    prompt: Optional[str] = Field(None, description="Prompt used for description generation")
    model: Optional[str] = Field(None, description="Model used for generating descriptions")
    model_parameters: Optional[dict] = Field(None, description="Parameters used for the model")
    missing_column_descriptions: Optional[int] = Field(None, ge=0, description="Number of columns with missing or empty descriptions")
    missing_table_descriptions: Optional[int] = Field(None, ge=0, description="Number of tables with missing or empty descriptions")
    hallucinated_column_descriptions: Optional[int] = Field(None, ge=0, description="Number of hallucinated columns")
    hallucinated_table_descriptions: Optional[int] = Field(None, ge=0, description="Number of hallucinated tables")
    ollama_config: Optional[dict] = Field(None, description="Ollama configuration if applicable")
    extra: Optional[dict] = Field(None, description="Any additional metrics or information related to the description generation process")

    class Config:
        exclude_none = True  # Exclude None fields in JSON output

# Define the modular metrics class
class ExperimentMetrics(BaseModel):
    test_id: Optional[str] = Field(None, description="Name of the test")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(), description="Experiment timestamp")
    hardware: HardwareData = Field(default_factory=lambda: HardwareData(), description="Hardware specifications")
    desc_gen_metrics: Optional[DescriptionGenerationMetrics] = Field(None, description="Description generation metrics")
    embedding_model: Optional[str] = Field(None, description="Embedding Model used")
    #metrics for similarity scores => many more of these than the others

    # Custom validation for metrics
    @field_validator("accuracy", allow_reuse=True)
    def check_accuracy(cls, v):
        if v is not None and (v < 0 or v > 1):
            raise ValueError("Accuracy must be between 0 and 1")
        return v

    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
        exclude_none = True  # Exclude None fields in JSON output

# Simulated experiment functions for different tests
def run_test_a(algo: str, lr: float) -> dict:
    import time
    import psutil
    import os
    start_time = time.perf_counter()
    process = psutil.Process(os.getpid())
    time.sleep(0.1)  # Simulate computation
    return {
        "algorithm": algo,
        "learning_rate": lr,
        "accuracy": 0.95,
        "latency": time.perf_counter() - start_time
    }

def run_test_b(algo: str) -> dict:
    import psutil
    import os
    process = psutil.Process(os.getpid())
    return {
        "algorithm": algo,
        "memory_usage": process.memory_info().rss / 1024**2,
        "custom_metric": 42.0
    }

# Main experiment loop
def collect_metrics(config: dict) -> list[Metrics]:
    results = []
    algorithms = config["variations"]["algorithm"]
    learning_rates = config["variations"]["parameters"]["learning_rate"]
    combinations = list(itertools.product(algorithms, learning_rates))

    for algo, lr in combinations:
        # Run Test A (includes accuracy and latency)
        metrics_data_a = run_test_a(algo, lr)
        metrics_a = Metrics(
            test_name="test_a",
            **metrics_data_a  # Only pass relevant metrics
        )
        results.append(metrics_a)

        # Run Test B (includes memory_usage and custom_metric)
        metrics_data_b = run_test_b(algo)
        metrics_b = ExperimentMetrics(
            test_name="test_b",
            **metrics_data_b
        )
        results.append(metrics_b)

    return results

# Save results to JSON
def save_to_json(results: list[ExperimentMetrics], filename: str):
    results_dict = [result.dict(exclude_none=True) for result in results]
    with open(filename, "w") as f:
        json.dump(results_dict, f, indent=2)

# Example configuration
config = {
    "variations": {
        "algorithm": ["algo1", "algo2"],
        "parameters": {"learning_rate": [0.01, 0.1]}
    }
}

# Run experiments and save results
if __name__ == "__main__":
    results = collect_metrics(config)
    save_to_json(results, "experiment_results.json")

