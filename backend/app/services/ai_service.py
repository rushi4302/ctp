import io
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

from app.core.config import settings

logger = logging.getLogger(__name__)

# Model mapping from TFLite model to standard civic categories
TFLITE_LABEL_MAPPING = {
    "pothole": "Pothole/Road Damage",
    "trash": "Garbage",
    "flood": "Drainage Problem",
    "homeless_people": "Other",
}



class AIService:
    _nlp_model = None
    _nlp_tokenizer = None
    _nlp_loaded = False
    _nlp_load_error: Optional[str] = None

    _tflite_interpreter = None
    _tflite_labels: List[str] = []
    _tflite_loaded = False
    _tflite_load_error: Optional[str] = None

    _yolo_model = None
    _yolo_loaded = False
    _yolo_load_error: Optional[str] = None

    @classmethod
    def _find_asset_path(cls, relative_path: str) -> Optional[Path]:
        """Searches for model asset in common locations."""
        candidates = [
            Path(relative_path),
            Path("..") / relative_path,
            Path(__file__).resolve().parent.parent.parent.parent / relative_path,
        ]
        if settings.ai_model_path:
            candidates.insert(0, Path(settings.ai_model_path) / relative_path)

        for c in candidates:
            if c.exists():
                return c.resolve()
        return None

    @classmethod
    def load_nlp_model(cls) -> bool:
        """Lazily load XLM-RoBERTa civic NLP model once and cache in memory."""
        if cls._nlp_loaded:
            return cls._nlp_model is not None

        cls._nlp_loaded = True
        model_dir = cls._find_asset_path("ai/model/civic_nlp_model")
        if not model_dir:
            cls._nlp_load_error = "XLM-RoBERTa civic_nlp_model directory not found."
            logger.warning(cls._nlp_load_error)
            return False

        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            logger.info(f"Loading civic NLP model from {model_dir}...")
            cls._nlp_tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
            cls._nlp_model = AutoModelForSequenceClassification.from_pretrained(str(model_dir))
            cls._nlp_model.eval()
            logger.info("Civic NLP model loaded successfully.")
            return True
        except Exception as e:
            cls._nlp_load_error = f"Failed to load NLP model: {e}"
            logger.error(cls._nlp_load_error)
            cls._nlp_model = None
            cls._nlp_tokenizer = None
            return False

    @classmethod
    def load_tflite_model(cls) -> bool:
        """Lazily load civic_model.tflite image model once and cache in memory."""
        if cls._tflite_loaded:
            return cls._tflite_interpreter is not None

        cls._tflite_loaded = True
        model_file = cls._find_asset_path("ai/model/civic_model.tflite")
        labels_file = cls._find_asset_path("ai/model/labels.txt")

        if not model_file or not labels_file:
            cls._tflite_load_error = "civic_model.tflite or labels.txt not found."
            logger.warning(cls._tflite_load_error)
            return False

        try:
            try:
                from ai_edge_litert.interpreter import Interpreter
            except ImportError:
                import tensorflow as tf
                Interpreter = tf.lite.Interpreter

            with open(labels_file, "r") as f:
                cls._tflite_labels = [line.strip() for line in f if line.strip()]

            cls._tflite_interpreter = Interpreter(model_path=str(model_file))
            cls._tflite_interpreter.allocate_tensors()
            logger.info("Civic TFLite image model loaded successfully.")
            return True
        except Exception as e:
            cls._tflite_load_error = f"Failed to load TFLite model: {e}"
            logger.error(cls._tflite_load_error)
            cls._tflite_interpreter = None
            return False

    @classmethod
    def load_yolo_model(cls) -> bool:
        """Lazily load YOLOv8n pretrained model for supplementary object detection."""
        if cls._yolo_loaded:
            return cls._yolo_model is not None

        cls._yolo_loaded = True
        if settings.yolo_model_path.strip():
            configured_path = Path(settings.yolo_model_path).expanduser()
            candidates = (
                [configured_path]
                if configured_path.is_absolute()
                else [configured_path, Path(__file__).resolve().parents[3] / configured_path]
            )
            yolo_file = next(
                (candidate.resolve() for candidate in candidates if candidate.is_file()),
                None,
            )
        else:
            yolo_file = cls._find_asset_path("ai/yolov8n.pt")
        if not yolo_file or not yolo_file.is_file():
            cls._yolo_load_error = "yolov8n.pt model not found."
            logger.warning(cls._yolo_load_error)
            return False

        try:
            from ultralytics import YOLO

            cls._yolo_model = YOLO(str(yolo_file))
            if settings.yolo_model_path.strip():
                model_names = cls._yolo_model.names
                model_names = (
                    {int(key): str(value).strip().lower() for key, value in model_names.items()}
                    if isinstance(model_names, dict)
                    else dict(enumerate(str(value).strip().lower() for value in model_names))
                )
                configured_names = [
                    name.strip().lower()
                    for name in settings.yolo_class_names.split(",")
                    if name.strip()
                ]
                if not configured_names:
                    raise ValueError("YOLO_CLASS_NAMES must declare at least one class name")
                expected_names = dict(enumerate(configured_names))
                if model_names != expected_names:
                    raise ValueError(
                        f"Custom YOLO model class names must be {expected_names}; found {model_names}"
                    )
            logger.info("YOLO model loaded from %s.", yolo_file)
            return True
        except Exception as e:
            cls._yolo_load_error = f"Failed to load YOLO model: {e}"
            logger.error(cls._yolo_load_error)
            cls._yolo_model = None
            return False

    @classmethod
    def classify_text(cls, text: str) -> Dict[str, Any]:
        """
        Classifies complaint text using the trained XLM-RoBERTa model.
        Returns prediction category, confidence score, and model info.
        """
        if not text or not text.strip():
            return {
                "available": True,
                "category": None,
                "confidence": 0.0,
                "model": "none",
            }

        if not cls.load_nlp_model():
            return {
                "available": False,
                "error": cls._nlp_load_error or "NLP model unavailable",
                "category": None,
                "confidence": None,
                "model": "xlm-roberta",
            }

        try:
            import torch

            inputs = cls._nlp_tokenizer(
                text.strip(),
                return_tensors="pt",
                truncation=True,
                padding=True,
                max_length=128,
            )

            with torch.no_grad():
                outputs = cls._nlp_model(**inputs)
                probabilities = torch.softmax(outputs.logits, dim=1)[0]
                prediction_idx = torch.argmax(probabilities).item()
                confidence = float(probabilities[prediction_idx].item())

            predicted_label = cls._nlp_model.config.id2label.get(
                prediction_idx,
                str(prediction_idx),
            )
            class_predictions = [
                {
                    "category": cls._nlp_model.config.id2label.get(index, str(index)),
                    "score": round(float(score.item()), 4),
                }
                for index, score in enumerate(probabilities)
            ]
            class_predictions.sort(key=lambda item: item["score"], reverse=True)

            return {
                "available": True,
                "category": predicted_label,
                "confidence": round(confidence, 4),
                "class_predictions": class_predictions,
                "model": "xlm-roberta",
            }
        except Exception as e:
            logger.error(f"Error during NLP classification: {e}")
            return {
                "available": False,
                "error": str(e),
                "category": None,
                "confidence": None,
                "model": "xlm-roberta",
            }

    @classmethod
    def classify_image(cls, image_source: str | bytes) -> Dict[str, Any]:
        """
        Classifies civic issue image using the trained civic_model.tflite.
        """
        if not cls.load_tflite_model():
            return {
                "available": False,
                "error": cls._tflite_load_error or "TFLite model unavailable",
                "category": None,
                "confidence": None,
                "model": "civic_tflite",
            }

        try:
            if isinstance(image_source, bytes):
                img = Image.open(io.BytesIO(image_source))
            else:
                img = Image.open(image_source)

            img = img.convert("RGB").resize((224, 224))
            img_array = np.array(img, dtype=np.float32) / 255.0
            img_array = np.expand_dims(img_array, axis=0)

            input_details = cls._tflite_interpreter.get_input_details()
            output_details = cls._tflite_interpreter.get_output_details()

            cls._tflite_interpreter.set_tensor(input_details[0]["index"], img_array)
            cls._tflite_interpreter.invoke()
            output = cls._tflite_interpreter.get_tensor(output_details[0]["index"])[0]

            prediction_index = int(np.argmax(output))
            raw_confidence = float(output[prediction_index])
            raw_label = (
                cls._tflite_labels[prediction_index]
                if prediction_index < len(cls._tflite_labels)
                else "unknown"
            )

            standard_category = TFLITE_LABEL_MAPPING.get(
                raw_label.lower(),
                raw_label.capitalize(),
            )
            class_predictions = []
            for index, score in enumerate(output.tolist()):
                label = (
                    cls._tflite_labels[index]
                    if index < len(cls._tflite_labels)
                    else f"class_{index}"
                )
                class_predictions.append(
                    {
                        "category": TFLITE_LABEL_MAPPING.get(
                            label.lower(), label.capitalize()
                        ),
                        "raw_label": label,
                        "score": round(float(score), 4),
                    }
                )
            class_predictions.sort(key=lambda item: item["score"], reverse=True)

            return {
                "available": True,
                "category": standard_category,
                "raw_label": raw_label,
                "confidence": round(raw_confidence, 4),
                "class_predictions": class_predictions,
                "model": "civic_tflite",
            }
        except Exception as e:
            logger.error(f"Error during TFLite classification: {e}")
            return {
                "available": False,
                "error": str(e),
                "category": None,
                "confidence": None,
                "model": "civic_tflite",
            }

    @classmethod
    def detect_objects_yolo(cls, image_source: str | bytes) -> Dict[str, Any]:
        """
        Runs optional YOLO detection; generic weights are not civic predictions.
        """
        if not cls.load_yolo_model():
            return {
                "available": False,
                "error": cls._yolo_load_error or "YOLO model unavailable",
                "detections": [],
                "model": "yolov8n-pretrained",
            }

        try:
            if isinstance(image_source, bytes):
                img = Image.open(io.BytesIO(image_source)).convert("RGB")
            else:
                img = Image.open(image_source).convert("RGB")

            results = cls._yolo_model(img, verbose=False)
            detections = []
            for r in results:
                for box in r.boxes:
                    cls_id = int(box.cls[0])
                    conf = float(box.conf[0])
                    coordinates = [float(value) for value in box.xyxy[0].tolist()]
                    detections.append({
                        "class_id": cls_id,
                        "label": cls._yolo_model.names.get(cls_id, f"class_{cls_id}"),
                        "confidence": round(conf, 4),
                        "bbox_xyxy": [round(value, 2) for value in coordinates],
                    })

            model_name = (
                "custom-civic-yolov8"
                if settings.yolo_model_path.strip()
                else "yolov8n-pretrained-generic"
            )
            return {
                "available": True,
                "detections": detections,
                "model": model_name,
            }
        except Exception as e:
            logger.error(f"Error during YOLO detection: {e}")
            return {
                "available": False,
                "error": str(e),
                "detections": [],
                "model": "custom-civic-yolov8" if settings.yolo_model_path.strip() else "yolov8n-pretrained-generic",
            }

    @classmethod
    def analyze_report(
        cls,
        text: Optional[str] = None,
        image_source: Optional[str | bytes] = None,
    ) -> Dict[str, Any]:
        """
        Text and image classifiers provide advisory categories. YOLO object
        detections are returned separately and never treated as categories.
        Classifier disagreements are surfaced as uncertain.
        """
        started_at = time.perf_counter()
        text_result = (
            cls._measure_model_call(cls.classify_text, text) if text else None
        )
        image_result = (
            cls._measure_model_call(cls.classify_image, image_source)
            if image_source
            else None
        )
        object_result = None
        if image_source and settings.yolo_model_path.strip():
            object_result = cls._measure_model_call(
                cls.detect_objects_yolo, image_source
            )
        elif image_source:
            object_result = {
                "available": False,
                "error": "Custom civic YOLO weights are not configured.",
                "detections": [],
                "model": "custom-civic-yolov8",
                "model_name": "custom-civic-yolov8",
                "model_version": None,
                "status": "unavailable",
                "processing_time_ms": 0.0,
            }

        suggested_category: Optional[str] = None
        suggested_confidence: Optional[float] = None
        primary_source = "none"

        predictions = [
            result
            for result in (text_result, image_result)
            if result and result.get("available") and result.get("category")
        ]
        if len(predictions) == 1:
            suggested_category = predictions[0]["category"]
            suggested_confidence = predictions[0].get("confidence")
            primary_source = "nlp" if predictions[0] is text_result else "image"
        elif len(predictions) == 2:
            if predictions[0]["category"] == predictions[1]["category"]:
                suggested_category = predictions[0]["category"]
                confidences = [
                    result.get("confidence")
                    for result in predictions
                    if isinstance(result.get("confidence"), (int, float))
                ]
                # Scores are uncalibrated; use the lower value without a boost.
                suggested_confidence = min(confidences) if confidences else None
                primary_source = "multimodal_consensus"
            else:
                primary_source = "model_disagreement"

        return {
            "suggested_category": suggested_category,
            "suggested_confidence": suggested_confidence,
            "primary_source": primary_source,
            "confidence_calibrated": False,
            "text_analysis": text_result,
            "image_analysis": image_result,
            "object_detection_analysis": object_result,
            "processing_time_ms": round(
                (time.perf_counter() - started_at) * 1000.0, 3
            ),
        }

    @staticmethod
    def _measure_model_call(call, *args, **kwargs) -> Dict[str, Any]:
        """Add backward-compatible model status and measured call time metadata."""
        started_at = time.perf_counter()
        call_name = getattr(call, "__name__", "unknown")
        model_names = {
            "classify_text": "xlm-roberta",
            "classify_image": "civic_tflite",
            "detect_objects_yolo": "custom-civic-yolov8",
        }
        try:
            # Keep one invocation per model and isolate unexpected inference
            # errors so another available modality can still return a result.
            result = call(*args, **kwargs)
            result = dict(result)
        except Exception as exc:
            logger.exception("AI model call %s failed", call_name)
            result = {
                "available": False,
                "error": f"Model inference failed: {exc}",
                "category": None,
                "confidence": None,
                "model": model_names.get(call_name, call_name),
            }
        elapsed_ms = round((time.perf_counter() - started_at) * 1000.0, 3)
        result.setdefault("model_name", result.get("model"))
        # Most bundled artifacts do not include a semantic version. Keep this
        # explicitly null instead of guessing one from a directory name.
        result.setdefault("model_version", None)
        result.setdefault(
            "status", "available" if result.get("available") else "unavailable"
        )
        result["processing_time_ms"] = elapsed_ms
        return result
