"""Create a CPU INT8 XLM-R package and compare predictions with the original."""
import argparse
import json
import shutil
import time
from pathlib import Path

import torch
import torch.nn as nn
from transformers import AutoModelForSequenceClassification, AutoTokenizer


EXAMPLES = [
    "set an alarm for seven tomorrow",
    "what is the weather today",
    "play some music",
    "поставь будильник на семь утра",
    "какая сегодня погода",
    "включи музыку",
]


def directory_size(folder: Path) -> int:
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())


def predict(model, tokenizer, text: str):
    encoded = tokenizer(text, return_tensors="pt", truncation=True, max_length=64)
    start = time.perf_counter()
    with torch.inference_mode():
        probabilities = torch.softmax(model(**encoded).logits, dim=-1)[0]
    elapsed = time.perf_counter() - start
    confidence, class_id = torch.max(probabilities, dim=0)
    label = model.config.id2label.get(int(class_id), str(int(class_id)))
    return str(label), float(confidence), elapsed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="models/xlmr_model")
    parser.add_argument("--output", default="models/xlmr_int8")
    args = parser.parse_args()
    source, output = Path(args.source), Path(args.output)
    if not (source / "config.json").exists():
        raise SystemExit(f"Model was not found: {source}")
    output.mkdir(parents=True, exist_ok=True)

    tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=True)
    original = AutoModelForSequenceClassification.from_pretrained(source, local_files_only=True).cpu().eval()
    quantized = torch.ao.quantization.quantize_dynamic(original, {nn.Linear}, dtype=torch.qint8).eval()

    tokenizer.save_pretrained(output)
    original.config.save_pretrained(output)
    torch.save(quantized.state_dict(), output / "quantized_state.pt")

    comparisons = []
    for text in EXAMPLES:
        original_label, original_confidence, original_time = predict(original, tokenizer, text)
        int8_label, int8_confidence, int8_time = predict(quantized, tokenizer, text)
        comparisons.append({
            "text": text,
            "original_label": original_label,
            "int8_label": int8_label,
            "same_label": original_label == int8_label,
            "original_confidence": original_confidence,
            "int8_confidence": int8_confidence,
            "original_ms": original_time * 1000,
            "int8_ms": int8_time * 1000,
        })

    result = {
        "source_size_mb": directory_size(source) / 1024 / 1024,
        "int8_size_mb": directory_size(output) / 1024 / 1024,
        "examples": comparisons,
        "note": "Run the full test set before reporting the final Macro F1.",
    }
    (output / "compression_results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"\nTo use INT8, set XLMR_MODEL_DIR={output}")


if __name__ == "__main__":
    main()
