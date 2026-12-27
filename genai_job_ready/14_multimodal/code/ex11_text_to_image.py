"""Text to image with a small Stable Diffusion model on CPU: steps, guidance, time, CLIP score.

    python -B ex11_text_to_image.py          # several minutes on CPU
Model: segmind/tiny-sd (CreativeML OpenRAIL-M, which restricts some uses).
The safety checker is not loaded here. A product needs input and output moderation.
"""
import time

import torch
from diffusers import StableDiffusionPipeline

from common import SAMPLES, set_threads
from ex03_clip import embed_images, embed_texts

PROMPTS = ["a red bicycle leaning against a white wall", "a bowl of green apples on a wooden table"]
RUNS = [(4, 7.5), (12, 7.5), (25, 7.5), (25, 1.0)]       # (steps, guidance)


def main():
    set_threads()
    pipe = StableDiffusionPipeline.from_pretrained("segmind/tiny-sd", torch_dtype=torch.float32,
                                                   safety_checker=None, requires_safety_checker=False)
    pipe.set_progress_bar_config(disable=True)
    texts = embed_texts(PROMPTS)
    print(f"{'steps':>5} {'guidance':>9} {'sec/image':>10} {'CLIP similarity':>16}")
    for steps, guidance in RUNS:
        paths, start = [], time.perf_counter()
        for i, prompt in enumerate(PROMPTS):
            image = pipe(prompt, num_inference_steps=steps, guidance_scale=guidance,
                         generator=torch.Generator().manual_seed(7)).images[0]
            paths.append(SAMPLES / f"gen_{i}_{steps}_{int(guidance)}.png")
            image.save(paths[-1])
        seconds = (time.perf_counter() - start) / len(PROMPTS)
        similarity = (embed_images(paths) * texts).sum(1).mean().item()
        print(f"{steps:5} {guidance:9} {seconds:10.0f} {similarity:16.3f}")


if __name__ == "__main__":
    main()
