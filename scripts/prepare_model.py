"""Explicit ONLINE installation step, never called by the application."""

import argparse

from core.config import Settings
from embeddings.local_model import verify_model, write_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Explicitly authorize downloading the configured model files",
    )
    args = parser.parse_args()
    if not args.download:
        parser.error(
            "Use --download on a connected preparation machine; no runtime downloads are allowed"
        )
    settings = Settings()
    folder = settings.embedding_model_path
    if folder.exists() and any(folder.iterdir()):
        verify_model(settings)
        print("Existing verified artifact reused; no download needed")
        return
    from huggingface_hub import snapshot_download

    snapshot_download(
        repo_id=settings.embedding_model,
        revision=settings.embedding_revision,
        local_dir=folder,
        token=False,
        allow_patterns=[
            "modules.json",
            "config.json",
            "config_sentence_transformers.json",
            "sentence_bert_config.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "special_tokens_map.json",
            "vocab.txt",
            "model.safetensors",
            "1_Pooling/config.json",
        ],
    )
    write_manifest(
        folder, settings.embedding_model, settings.embedding_revision, settings.embedding_dimension
    )
    print(
        "Prepared and checksummed local model. Copy the entire model directory to the offline machine."
    )


if __name__ == "__main__":
    main()
