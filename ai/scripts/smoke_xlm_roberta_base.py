#!/usr/bin/env python3
"""Run local XLM-RoBERTa encoder smoke checks without category prediction."""

from pathlib import Path
from time import perf_counter

import torch
from transformers import AutoModel, AutoTokenizer


ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "ai" / "models" / "xlm-roberta-base"
SAMPLES = {
    "English": "A pothole is blocking the road near the park.",
    "Hindi": "सड़क पर बड़ा गड्ढा है।",
    "Hinglish": "Road pe bada pothole hai, please fix it.",
}


def main() -> int:
    if not (MODEL_DIR / "model.safetensors").is_file():
        print(f"XLM-RoBERTa files are missing at {MODEL_DIR}")
        print("Run: python ai/scripts/download_xlm_roberta_base.py")
        return 2

    torch.set_num_threads(2)
    tokenizer = AutoTokenizer.from_pretrained(str(MODEL_DIR), local_files_only=True)
    model = AutoModel.from_pretrained(
        str(MODEL_DIR), local_files_only=True, use_safetensors=True
    ).eval()
    print("Loaded pretrained tokenizer and base encoder (no classification head).")

    for language, text in SAMPLES.items():
        started = perf_counter()
        inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=128)
        with torch.inference_mode():
            output = model(**inputs)
        elapsed_ms = (perf_counter() - started) * 1000
        print(
            f"{language}: tokens={inputs['input_ids'].shape[1]}, "
            f"hidden_shape={tuple(output.last_hidden_state.shape)}, "
            f"tokenize_plus_forward_ms={elapsed_ms:.1f}"
        )

    print("No civic labels, categories, confidence scores, or predictions were produced.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
