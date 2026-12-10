#!/usr/bin/env python3
"""Download only the local files needed for XLM-RoBERTa base inference."""

from pathlib import Path

from huggingface_hub import snapshot_download


ROOT = Path(__file__).resolve().parents[2]
MODEL_ID = "FacebookAI/xlm-roberta-base"
DESTINATION = ROOT / "ai" / "models" / "xlm-roberta-base"


def main() -> None:
    path = snapshot_download(
        repo_id=MODEL_ID,
        local_dir=str(DESTINATION),
        allow_patterns=[
            "config.json",
            "model.safetensors",
            "sentencepiece.bpe.model",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "README.md",
        ],
    )
    print(f"Downloaded {MODEL_ID} files to {path}")
    print("This is a pretrained encoder, not a civic complaint classifier.")


if __name__ == "__main__":
    main()
