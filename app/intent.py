import asyncio
from dataclasses import dataclass
from pathlib import Path

import torch
import torch.nn as nn
from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer


@dataclass(frozen=True)
class IntentPrediction:
    label: str
    confidence: float


class IntentClassifier:
    def __init__(self, model_dir: Path):
        if not model_dir.exists() or not (model_dir / "config.json").exists():
            raise RuntimeError(
                f"Модель не найдена: {model_dir}. "
                "Скопируйте содержимое папки xlmr_model в models/xlmr_model."
            )
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
        quantized_path = model_dir / "quantized_state.pt"
        if quantized_path.exists():
            self.device = torch.device("cpu")
            config = AutoConfig.from_pretrained(model_dir, local_files_only=True)
            base_model = AutoModelForSequenceClassification.from_config(config)
            self.model = torch.ao.quantization.quantize_dynamic(
                base_model, {nn.Linear}, dtype=torch.qint8
            )
            self.model.load_state_dict(
                torch.load(quantized_path, map_location="cpu", weights_only=False)
            )
        else:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.model = AutoModelForSequenceClassification.from_pretrained(
                model_dir, local_files_only=True
            ).to(self.device)
        self.model.eval()

    def _predict_sync(self, text: str) -> IntentPrediction:
        encoded = self.tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            max_length=64,
            padding=False,
        )
        encoded = {key: value.to(self.device) for key, value in encoded.items()}
        with torch.inference_mode():
            probabilities = torch.softmax(self.model(**encoded).logits, dim=-1)[0]
        confidence, class_id = torch.max(probabilities, dim=0)
        index = int(class_id.item())
        label = self.model.config.id2label.get(index, self.model.config.id2label.get(str(index), str(index)))
        return IntentPrediction(str(label), float(confidence.item()))

    async def predict(self, text: str) -> IntentPrediction:
        return await asyncio.to_thread(self._predict_sync, text)
