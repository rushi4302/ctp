from pathlib import Path
import sys
from io import BytesIO
from types import SimpleNamespace

from fastapi import status
from PIL import Image

from app.services.ai_service import AIService

SAMPLE_IMAGE = Path(__file__).resolve().parents[2] / "ai" / "test_images" / "sample2.jpg"


def test_ai_text_classifier_reports_missing_model_explicitly():
    result = AIService.classify_text("Huge pothole on the road causing traffic hazard")
    assert result["available"] is False
    assert result["category"] is None
    assert "not found" in result["error"]


def test_ai_image_classification_real():
    result = AIService.classify_image(str(SAMPLE_IMAGE))
    assert result["available"] is True
    assert result["category"] == "Pothole/Road Damage"
    assert result["confidence"] is not None
    assert result["confidence"] > 0.5


def test_ai_multimodal_consensus():
    result = AIService.analyze_report(
        text="Huge pothole on the road causing traffic hazard",
        image_source=str(SAMPLE_IMAGE),
    )
    assert result["suggested_category"] == "Pothole/Road Damage"
    assert result["suggested_confidence"] is not None
    assert result["suggested_confidence"] > 0.5



def test_ai_fallback_empty_inputs():
    res = AIService.analyze_report(text="", image_source=None)
    assert res["suggested_category"] is None
    assert res["primary_source"] == "none"


def test_ai_classifier_disagreement_does_not_force_a_category(monkeypatch):
    monkeypatch.setattr(
        AIService,
        "classify_text",
        lambda _text: {"available": True, "category": "Garbage", "confidence": 0.72, "model": "xlm-roberta"},
    )
    monkeypatch.setattr(
        AIService,
        "classify_image",
        lambda _image: {"available": True, "category": "Pothole/Road Damage", "confidence": 0.98, "model": "civic_tflite"},
    )
    monkeypatch.setattr(AIService, "detect_objects_yolo", lambda _image: {"available": False, "detections": []})
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")

    result = AIService.analyze_report("Garbage around bins", b"image")

    assert result["suggested_category"] is None
    assert result["suggested_confidence"] is None
    assert result["primary_source"] == "model_disagreement"
    assert result["confidence_calibrated"] is False


def test_ai_agreement_does_not_inflate_uncalibrated_scores(monkeypatch):
    monkeypatch.setattr(
        AIService,
        "classify_text",
        lambda _text: {"available": True, "category": "Garbage", "confidence": 0.72, "model": "xlm-roberta"},
    )
    monkeypatch.setattr(
        AIService,
        "classify_image",
        lambda _image: {"available": True, "category": "Garbage", "confidence": 0.91, "model": "civic_tflite"},
    )
    monkeypatch.setattr(AIService, "detect_objects_yolo", lambda _image: {"available": False, "detections": []})
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")

    result = AIService.analyze_report("Trash on the footpath", b"image")

    assert result["suggested_category"] == "Garbage"
    assert result["suggested_confidence"] == 0.72
    assert result["primary_source"] == "multimodal_consensus"
    assert result["confidence_calibrated"] is False


def test_yolo_detection_response_includes_box_coordinates(monkeypatch):
    image_bytes = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(image_bytes, format="PNG")
    box = SimpleNamespace(
        cls=[0],
        conf=[0.91],
        xyxy=[SimpleNamespace(tolist=lambda: [1.0, 2.0, 7.0, 6.0])],
    )
    model = lambda _image, **_kwargs: [SimpleNamespace(boxes=[box])]
    model.names = {0: "pothole", 1: "garbage", 2: "waterlogging", 3: "streetlight"}
    monkeypatch.setattr(AIService, "_yolo_loaded", True)
    monkeypatch.setattr(AIService, "_yolo_model", model)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")

    result = AIService.detect_objects_yolo(image_bytes.getvalue())

    assert result["available"] is True
    assert result["model"] == "custom-civic-yolov8"
    assert result["detections"] == [
        {"label": "pothole", "confidence": 0.91, "bbox_xyxy": [1.0, 2.0, 7.0, 6.0]}
    ]


def test_yolo_custom_pothole_checkpoint_loads_once(monkeypatch, tmp_path):
    checkpoint = tmp_path / "best.pt"
    checkpoint.touch()
    load_calls = []

    class FakeYOLO:
        def __init__(self, path):
            load_calls.append(path)
            self.names = {0: "pothole"}

    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=FakeYOLO))
    monkeypatch.setattr(AIService, "_yolo_model", None)
    monkeypatch.setattr(AIService, "_yolo_loaded", False)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", str(checkpoint))
    monkeypatch.setattr("app.services.ai_service.settings.yolo_class_names", "pothole")

    assert AIService.load_yolo_model() is True
    assert AIService.load_yolo_model() is True
    assert len(load_calls) == 1


def test_yolo_checkpoint_class_mismatch_is_rejected(monkeypatch, tmp_path):
    checkpoint = tmp_path / "best.pt"
    checkpoint.touch()

    class FakeYOLO:
        def __init__(self, _path):
            self.names = {0: "pothole", 1: "garbage"}

    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=FakeYOLO))
    monkeypatch.setattr(AIService, "_yolo_model", None)
    monkeypatch.setattr(AIService, "_yolo_loaded", False)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", str(checkpoint))
    monkeypatch.setattr("app.services.ai_service.settings.yolo_class_names", "pothole")

    assert AIService.load_yolo_model() is False
    assert "must be" in AIService._yolo_load_error


def test_yolo_no_detections_and_invalid_image_are_reported(monkeypatch):
    model = lambda _image, **_kwargs: [SimpleNamespace(boxes=[])]
    model.names = {0: "pothole"}
    monkeypatch.setattr(AIService, "_yolo_loaded", True)
    monkeypatch.setattr(AIService, "_yolo_model", model)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")

    image_bytes = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(image_bytes, format="PNG")
    assert AIService.detect_objects_yolo(image_bytes.getvalue())["detections"] == []
    invalid = AIService.detect_objects_yolo(b"not an image")
    assert invalid["available"] is False
    assert invalid["detections"] == []


def test_ai_endpoint(client, citizen_headers):
    response = client.post(
        "/api/v1/reports/analyze-ai",
        json={"text": "Severe waterlogging and flooding after rains"},
        headers=citizen_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "suggested_category" in data
    assert "primary_source" in data


def test_model_status_reports_available_assets(client):
    response = client.get("/api/v1/ai/models")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["image_classifier"]["available"] is True
    assert data["text_classifier"]["available"] is False
    assert "not found" in data["text_classifier"]["error"]
    assert data["object_detector"]["available"] is False
    assert "ultralytics" in data["object_detector"]["error"]
