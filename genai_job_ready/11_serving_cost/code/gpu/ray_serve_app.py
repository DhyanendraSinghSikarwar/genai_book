"""NOT RUN (needs GPUs). Adapted from the Ray Serve LLM quick start (ray 2.61): `pip install "ray[llm]"`."""
from ray import serve
from ray.serve.llm import LLMConfig, build_openai_app

config = LLMConfig(
    model_loading_config=dict(model_id="qwen-7b", model_source="Qwen/Qwen2.5-7B-Instruct"),
    deployment_config=dict(autoscaling_config=dict(min_replicas=1, max_replicas=4)),
    accelerator_type="A10G",
)

serve.run(build_openai_app({"llm_configs": [config]}), blocking=True)
