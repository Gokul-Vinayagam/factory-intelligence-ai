"""Content-verified local model artifacts. No network access in this module."""

import hashlib
import json

MANIFEST = "factory-model.json"


def inventory(folder):
    result = {}
    for path in sorted(folder.rglob("*")):
        relative = path.relative_to(folder)
        if (
            path.is_file()
            and path.name != MANIFEST
            and not any(p.startswith(".") for p in relative.parts)
        ):
            with path.open("rb") as stream:
                result[relative.as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return result


def write_manifest(folder, model, revision, dimension):
    files = inventory(folder)
    required = {
        "modules.json",
        "config.json",
        "tokenizer.json",
        "model.safetensors",
        "1_Pooling/config.json",
    }
    if not required <= files.keys():
        raise ValueError(
            "Incomplete MiniLM artifact: missing required configuration/tokenizer/weights"
        )
    data = {"model": model, "revision": revision, "dimension": dimension, "files": files}
    (folder / MANIFEST).write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")


def verify_model(settings):
    folder = settings.embedding_model_path
    try:
        data = json.loads((folder / MANIFEST).read_text())
    except (OSError, ValueError) as exc:
        raise ValueError(
            "Local MiniLM artifact missing. Prepare it on an online machine with scripts.prepare_model; runtime never downloads weights."
        ) from exc
    if (data.get("model"), data.get("revision"), data.get("dimension")) != (
        settings.embedding_model,
        settings.embedding_revision,
        settings.embedding_dimension,
    ):
        raise ValueError("Local model metadata differs from configured model/revision/dimension")
    files = inventory(folder)
    if not files or files != data.get("files"):
        raise ValueError(
            "Local model files changed or are incomplete; restore the prepared artifact"
        )
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
