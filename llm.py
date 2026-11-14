"""GPU generation is separate from tools and evaluation references."""

import json

MODEL_ID = "Qwen/Qwen2.5-Coder-7B-Instruct"
REVISION = "c03e6d358207e414f1eca0bb1891e29f1db0e242"


class QwenPlanner:
    def __init__(self, model, tokenizer, generation_config):
        self.model = model
        self.tokenizer = tokenizer
        self.generation_config = generation_config

    def __call__(self, prompt, payload):
        import torch

        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
        inputs = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True,
            return_dict=True, return_tensors="pt",
        ).to(self.model.device)
        with torch.inference_mode():
            ids = self.model.generate(
                **inputs, generation_config=self.generation_config,
            )
        return self.tokenizer.decode(
            ids[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True,
        ).strip()


def load_qwen_4bit(model_path=None, offline=False):
    """Use a downloaded local directory for offline inference.

    The default remote model is for Kaggle development with Internet enabled.
    This function never uses commercial inference APIs.
    """
    import torch
    from transformers import (
        AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, GenerationConfig,
    )

    if not torch.cuda.is_available():
        raise RuntimeError("Cần GPU CUDA để nạp model 4-bit của bài này.")
    location = model_path or MODEL_ID
    revision = {} if model_path else {"revision": REVISION}
    tokenizer = AutoTokenizer.from_pretrained(
        location, local_files_only=offline, **revision,
    )
    model = AutoModelForCausalLM.from_pretrained(
        location,
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=torch.float16,
        ),
        dtype=torch.float16, device_map={"": 0},
        attn_implementation="sdpa", use_safetensors=True,
        local_files_only=offline, **revision,
    )
    model.eval()
    generation_config = GenerationConfig(
        do_sample=False, max_new_tokens=96,
        eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    )
    return QwenPlanner(model, tokenizer, generation_config)
