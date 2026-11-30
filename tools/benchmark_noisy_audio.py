"""Evaluate clean/noisy WAV files and save real end-to-end experiment results."""
import argparse
import asyncio
import csv
import json
import random
import time
import wave
from pathlib import Path

from app.asr import SpeechRecognizer
from app.intent import IntentClassifier


def add_noise(source: Path, output: Path, strength: float, seed: int = 42):
    random.seed(seed)
    with wave.open(str(source), "rb") as reader:
        params = reader.getparams()
        if params.sampwidth != 2:
            raise ValueError(f"Only PCM16 WAV is supported: {source}")
        frames = bytearray(reader.readframes(reader.getnframes()))
    for index in range(0, len(frames), 2):
        sample = int.from_bytes(frames[index:index + 2], "little", signed=True)
        noisy = int(max(-32768, min(32767, sample + random.gauss(0, 32767 * strength))))
        frames[index:index + 2] = noisy.to_bytes(2, "little", signed=True)
    with wave.open(str(output), "wb") as writer:
        writer.setparams(params)
        writer.writeframes(frames)


async def run(args):
    asr = SpeechRecognizer(args.whisper_model, args.device, args.compute_type)
    classifier = IntentClassifier(Path(args.model))
    rows = list(csv.DictReader(open(args.manifest, encoding="utf-8")))
    output_folder = Path(args.output)
    output_folder.mkdir(parents=True, exist_ok=True)
    results = []
    for row in rows:
        clean_path = Path(row["file"])
        variants = [("clean", clean_path)]
        for name, strength in [("light_noise", 0.01), ("strong_noise", 0.03)]:
            noisy_path = output_folder / f"{clean_path.stem}_{name}.wav"
            add_noise(clean_path, noisy_path, strength)
            variants.append((name, noisy_path))
        for condition, audio_path in variants:
            start = time.perf_counter()
            transcript = await asr.transcribe(audio_path)
            asr_done = time.perf_counter()
            prediction = await classifier.predict(transcript.text)
            end = time.perf_counter()
            results.append({
                "file": str(clean_path), "condition": condition,
                "true_intent": row["true_intent"], "predicted_intent": prediction.label,
                "correct": prediction.label == row["true_intent"],
                "confidence": prediction.confidence, "transcript": transcript.text,
                "asr_seconds": asr_done - start, "intent_seconds": end - asr_done,
                "total_seconds": end - start,
            })
    summary = {}
    for condition in {item["condition"] for item in results}:
        selected = [item for item in results if item["condition"] == condition]
        summary[condition] = {
            "examples": len(selected),
            "intent_accuracy": sum(item["correct"] for item in selected) / len(selected),
            "average_total_seconds": sum(item["total_seconds"] for item in selected) / len(selected),
        }
    report = {"summary": summary, "results": results}
    report_path = output_folder / "noise_benchmark.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Full results: {report_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, help="CSV: file,true_intent")
    parser.add_argument("--model", default="models/xlmr_model")
    parser.add_argument("--output", default="experiments/noise")
    parser.add_argument("--whisper-model", default="small")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
