"""NOT RUN: needs a Tinker account and key. Method names checked against tinker 0.43.0.

Tinker: you write the training loop, the service runs it on its GPUs.
    pip install tinker==0.43.0     # TINKER_API_KEY must be set
"""
import tinker
from tinker import types

service = tinker.ServiceClient()
client = service.create_lora_training_client(base_model="Qwen/Qwen3-8B", rank=16).result()
tok = client.get_tokenizer()


def datum(prompt, answer):
    prompt_ids = tok.encode(prompt)
    answer_ids = tok.encode(answer, add_special_tokens=False) + [tok.eos_token_id]
    ids = prompt_ids + answer_ids
    weights = [0.0] * (len(prompt_ids) - 1) + [1.0] * len(answer_ids)  # score the answer only
    return types.Datum(model_input=types.ModelInput.from_ints(ids[:-1]),
                       loss_fn_inputs={"target_tokens": ids[1:], "weights": weights})


batch = [datum("Classify: my card never arrived\nLabel: ", "card_arrival")]
for step in range(20):
    client.forward_backward(batch, "cross_entropy").result()
    client.optim_step(adam_params=types.AdamParams(learning_rate=1e-4)).result()
sampler = client.save_weights_and_get_sampling_client(name="intent-v1").result()
