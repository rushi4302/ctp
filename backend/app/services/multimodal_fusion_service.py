"""Conservative fusion of independently produced civic AI evidence.

This module does not run models or treat raw model scores as calibrated
probabilities. It only combines the category evidence already returned by the
text classifier, image classifier, and optional object detector.
"""

from typing import Any, Dict, Optional


class MultimodalFusionService:
    """Return advisory category evidence without hiding model disagreement."""

    @staticmethod
    def fuse(
        nlp_prediction: Optional[Dict[str, Any]] = None,
        tflite_prediction: Optional[Dict[str, Any]] = None,
        yolo_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        source_categories = []
        classifier_results = []
        for source, result in (
            ("nlp", nlp_prediction),
            ("tflite", tflite_prediction),
        ):
            if result and result.get("available") and result.get("category"):
                category = result.get("fusion_category") or result.get("category")
                source_categories.append((source, category))
                classifier_results.append(result)

        yolo_categories = set()
        if yolo_result and yolo_result.get("available"):
            for detection in yolo_result.get("detections", []):
                if detection.get("above_threshold") is False:
                    continue
                category = detection.get("fusion_category")
                if category:
                    yolo_categories.add(category)
            source_categories.extend(("yolo", category) for category in sorted(yolo_categories))

        distinct_categories = {category for _, category in source_categories}
        suggested_category: Optional[str] = None
        suggested_confidence: Optional[float] = None
        primary_source = "none"
        model_agreement = "unavailable"
        uncertainty = True
        if len(distinct_categories) == 1:
            suggested_category = next(iter(distinct_categories))
            if len(source_categories) == 1:
                source = source_categories[0][0]
                primary_source = {"nlp": "nlp", "tflite": "image", "yolo": "yolo"}[source]
                model_agreement = "single_model"
                if source != "yolo":
                    suggested_confidence = classifier_results[0].get("confidence")
            else:
                primary_source = "multimodal_consensus"
                model_agreement = "agreement"
                # Raw scores from different model families are not calibrated
                # to a shared scale. Agreement supports a label only.
            uncertainty = model_agreement != "agreement"
        elif distinct_categories:
            primary_source = "model_disagreement"
            model_agreement = "disagreement"

        return {
            "suggested_category": suggested_category,
            "suggested_confidence": suggested_confidence,
            "primary_source": primary_source,
            "confidence_calibrated": False,
            "recommended_category": suggested_category,
            "fusion_confidence": suggested_confidence,
            "model_agreement": model_agreement,
            "uncertainty": uncertainty,
            "available_models": {
                "nlp": "not_requested" if nlp_prediction is None else nlp_prediction.get("status"),
                "tflite": "not_requested" if tflite_prediction is None else tflite_prediction.get("status"),
                "yolo": "not_requested" if yolo_result is None else yolo_result.get("status"),
            },
            "fusion_method": "categorical agreement; detector confidence is not averaged with classifier scores; raw confidence is uncalibrated",
        }
