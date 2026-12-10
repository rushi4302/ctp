from app.services.ai_service import AIService
from app.services.multimodal_fusion_service import MultimodalFusionService


def _nlp(category, score=0.8):
    return {
        "available": True,
        "category": category,
        "fusion_category": category,
        "confidence": score,
        "model": "xlm-roberta",
    }


def _image_result(category, score=0.75):
    return {
        "available": True,
        "category": category,
        "fusion_category": category,
        "confidence": score,
        "model": "civic_tflite",
    }


def _yolo(*categories):
    return {
        "available": True,
        "detections": [
            {"label": name.lower(), "fusion_category": category, "confidence": 0.91}
            for name, category in categories
        ],
        "model": "custom-civic-yolov8",
    }


def test_all_model_agreement_keeps_confidences_separate(monkeypatch):
    monkeypatch.setattr(AIService, "classify_text", lambda _text: _nlp("Garbage", 0.83))
    monkeypatch.setattr(AIService, "classify_image", lambda _source: _image_result("Garbage", 0.7))
    monkeypatch.setattr(AIService, "detect_objects_yolo", lambda _image: _yolo(("garbage", "Garbage")))
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/local/custom.pt")

    result = AIService.analyze_report("waste is piling up", b"image")

    assert result["recommended_category"] == "Garbage"
    assert result["model_agreement"] == "agreement"
    assert result["uncertainty"] is False
    assert result["fusion_confidence"] is None
    assert result["confidence_calibrated"] is False
    assert result["available_models"] == {"nlp": "available", "tflite": "available", "yolo": "available"}


def test_text_detector_disagreement_is_uncertain(monkeypatch):
    monkeypatch.setattr(AIService, "classify_text", lambda _text: _nlp("Garbage"))
    monkeypatch.setattr(AIService, "classify_image", lambda _image: {"available": False, "category": None, "model": "civic_tflite"})
    monkeypatch.setattr(AIService, "detect_objects_yolo", lambda _image: _yolo(("pothole", "Pothole/Road Damage")))
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/local/custom.pt")

    result = AIService.analyze_report("garbage pickup missed", b"image")

    assert result["recommended_category"] is None
    assert result["model_agreement"] == "disagreement"
    assert result["uncertainty"] is True


def test_text_only_returns_advisory_recommendation(monkeypatch):
    monkeypatch.setattr(AIService, "classify_text", lambda _text: _nlp("Streetlight Issue", 0.9))

    result = AIService.analyze_report("The streetlight is out.")

    assert result["recommended_category"] == "Streetlight Issue"
    assert result["primary_source"] == "nlp"
    assert result["uncertainty"] is True
    assert result["available_models"]["tflite"] == "not_requested"


def test_image_only_uses_available_classifier(monkeypatch):
    monkeypatch.setattr(AIService, "classify_image", lambda _source: _image_result("Pothole/Road Damage", 0.93))
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "")

    result = AIService.analyze_report(image_source=b"image")

    assert result["recommended_category"] == "Pothole/Road Damage"
    assert result["primary_source"] == "image"
    assert result["uncertainty"] is True
    assert result["available_models"]["nlp"] == "not_requested"


def test_yolo_only_returns_uncertain_detection_evidence(monkeypatch):
    monkeypatch.setattr(AIService, "classify_image", lambda _source: {
        "available": False, "category": None, "model": "civic_tflite",
    })
    monkeypatch.setattr(AIService, "detect_objects_yolo", lambda _image: _yolo(
        ("pothole", "Pothole/Road Damage")
    ))
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/local/custom.pt")

    result = AIService.analyze_report(image_source=b"image")

    assert result["recommended_category"] == "Pothole/Road Damage"
    assert result["primary_source"] == "yolo"
    assert result["model_agreement"] == "single_model"
    assert result["uncertainty"] is True
    assert result["fusion_confidence"] is None


def test_each_supported_pair_agrees_without_fusing_raw_scores():
    nlp = _nlp("Garbage", 0.98)
    image = _image_result("Garbage", 0.51)
    yolo = _yolo(("garbage", "Garbage"))
    combinations = [
        (nlp, image, None),
        (nlp, None, yolo),
        (None, image, yolo),
    ]

    for nlp_result, image_result, yolo_result in combinations:
        result = MultimodalFusionService.fuse(nlp_result, image_result, yolo_result)
        assert result["recommended_category"] == "Garbage"
        assert result["model_agreement"] == "agreement"
        assert result["uncertainty"] is False
        assert result["fusion_confidence"] is None
        assert result["confidence_calibrated"] is False


def test_yolo_detecting_multiple_categories_does_not_force_a_recommendation():
    result = MultimodalFusionService.fuse(yolo_result=_yolo(
        ("garbage", "Garbage"), ("pothole", "Pothole/Road Damage")
    ))

    assert result["recommended_category"] is None
    assert result["model_agreement"] == "disagreement"
    assert result["uncertainty"] is True


def test_flood_tflite_label_is_not_fused_as_drainage(monkeypatch):
    monkeypatch.setattr(AIService, "classify_text", lambda _text: _nlp("Drainage Problem"))
    monkeypatch.setattr(AIService, "classify_image", lambda _image: {
        "available": True, "category": "Drainage Problem", "fusion_category": "Flooding / Waterlogging",
        "confidence": 0.8, "model": "civic_tflite", "raw_label": "Flood",
    })
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "")

    result = AIService.analyze_report("sewage is overflowing", b"image")

    assert result["image_analysis"]["category"] == "Drainage Problem"  # compatibility preserved
    assert result["recommended_category"] is None
    assert result["model_agreement"] == "disagreement"
    assert result["uncertainty"] is True


def test_unavailable_models_are_reported_without_fabricating_a_result(monkeypatch):
    monkeypatch.setattr(AIService, "classify_text", lambda _text: {
        "available": False, "category": None, "model": "xlm-roberta", "error": "missing checkpoint"
    })
    monkeypatch.setattr(AIService, "classify_image", lambda _image: {
        "available": False, "category": None, "model": "civic_tflite", "error": "missing runtime"
    })
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "")

    result = AIService.analyze_report("unclear issue", b"image")

    assert result["recommended_category"] is None
    assert result["model_agreement"] == "unavailable"
    assert result["uncertainty"] is True
    assert result["available_models"]["nlp"] == "unavailable"
    assert result["available_models"]["tflite"] == "unavailable"


def test_empty_input_reports_no_models_requested():
    result = AIService.analyze_report(text="", image_source=None)

    assert result["recommended_category"] is None
    assert result["model_agreement"] == "unavailable"
    assert result["uncertainty"] is True
    assert result["available_models"] == {
        "nlp": "not_requested", "tflite": "not_requested", "yolo": "not_requested"
    }
