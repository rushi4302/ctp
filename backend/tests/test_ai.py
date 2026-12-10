from pathlib import Path
import sys
from io import BytesIO
from types import SimpleNamespace
import numpy as np

from fastapi import status
from PIL import Image

from app.services.ai_service import AIService

SAMPLE_IMAGE = Path(__file__).resolve().parents[2] / "ai" / "test_images" / "sample2.jpg"


def test_ai_text_classifier_reports_missing_model_explicitly(monkeypatch):
    monkeypatch.setattr(AIService, "_nlp_loaded", False)
    monkeypatch.setattr(AIService, "_nlp_model", None)
    monkeypatch.setattr(AIService, "_nlp_tokenizer", None)
    monkeypatch.setattr(AIService, "_nlp_load_error", None)
    monkeypatch.setattr(AIService, "_find_asset_path", lambda *_args: None)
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
    assert result["class_predictions"]
    assert result["class_predictions"][0]["category"] == result["category"]


def test_ai_multimodal_consensus(monkeypatch):
    monkeypatch.setattr(AIService, "classify_text", lambda _text: {
        "available": True, "category": "Pothole/Road Damage",
        "fusion_category": "Pothole/Road Damage", "confidence": 0.8, "model": "xlm-roberta",
    })
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "")
    result = AIService.analyze_report(
        text="Huge pothole on the road causing traffic hazard",
        image_source=str(SAMPLE_IMAGE),
    )
    assert result["suggested_category"] == "Pothole/Road Damage"
    assert result["suggested_confidence"] is None
    assert result["model_agreement"] == "agreement"
    assert result["uncertainty"] is False



def test_ai_fallback_empty_inputs():
    res = AIService.analyze_report(text="", image_source=None)
    assert res["suggested_category"] is None
    assert res["primary_source"] == "none"
    assert res["processing_time_ms"] >= 0


def test_ai_low_score_remains_advisory_and_is_not_calibrated(monkeypatch):
    monkeypatch.setattr(
        AIService,
        "classify_text",
        lambda _text: {
            "available": True,
            "category": "Garbage",
            "confidence": 0.12,
            "model": "xlm-roberta",
        },
    )
    result = AIService.analyze_report(text="ambiguous short report")
    assert result["suggested_category"] == "Garbage"
    assert result["suggested_confidence"] == 0.12
    assert result["confidence_calibrated"] is False


def test_ai_unavailable_model_status_is_explicit(monkeypatch):
    monkeypatch.setattr(
        AIService,
        "classify_text",
        lambda _text: {
            "available": False,
            "error": "checkpoint missing",
            "category": None,
            "confidence": None,
            "model": "xlm-roberta",
        },
    )
    result = AIService.analyze_report(text="pothole on road")
    assert result["suggested_category"] is None
    assert result["text_analysis"]["status"] == "unavailable"
    assert result["text_analysis"]["model_version"] is None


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
    assert result["processing_time_ms"] >= 0
    assert result["text_analysis"]["model_name"] == "xlm-roberta"
    assert result["text_analysis"]["model_version"] is None
    assert result["text_analysis"]["status"] == "available"
    assert result["text_analysis"]["processing_time_ms"] >= 0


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
    assert result["suggested_confidence"] is None
    assert result["primary_source"] == "multimodal_consensus"
    assert result["confidence_calibrated"] is False


def test_each_available_ai_model_is_invoked_once_per_analysis(monkeypatch):
    calls = {"text": 0, "image": 0, "yolo": 0}

    def classify_text(_text):
        calls["text"] += 1
        return {"available": True, "category": "Garbage", "confidence": 0.7, "model": "nlp"}

    def classify_image(_image):
        calls["image"] += 1
        return {"available": True, "category": "Garbage", "confidence": 0.8, "model": "tflite"}

    def detect_objects(_image):
        calls["yolo"] += 1
        return {"available": True, "detections": [], "model": "custom-civic-yolov8"}

    monkeypatch.setattr(AIService, "classify_text", classify_text)
    monkeypatch.setattr(AIService, "classify_image", classify_image)
    monkeypatch.setattr(AIService, "detect_objects_yolo", detect_objects)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")

    result = AIService.analyze_report("Garbage on the road", b"image")

    assert calls == {"text": 1, "image": 1, "yolo": 1}
    assert result["suggested_category"] == "Garbage"


def test_ai_model_exception_does_not_hide_other_model_results(monkeypatch):
    def failed_text(_text):
        raise RuntimeError("model is not usable")

    monkeypatch.setattr(AIService, "classify_text", failed_text)
    monkeypatch.setattr(
        AIService,
        "classify_image",
        lambda _image: {
            "available": True,
            "category": "Pothole/Road Damage",
            "confidence": 0.9,
            "model": "civic_tflite",
        },
    )
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "")

    result = AIService.analyze_report("A complaint", b"image")

    assert result["text_analysis"]["status"] == "unavailable"
    assert result["image_analysis"]["category"] == "Pothole/Road Damage"
    assert result["suggested_category"] == "Pothole/Road Damage"


def test_yolo_detection_response_includes_box_coordinates(monkeypatch):
    image_bytes = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(image_bytes, format="PNG")
    box = SimpleNamespace(
        cls=[0],
        conf=[0.91],
        xyxy=[SimpleNamespace(tolist=lambda: [1.0, 2.0, 7.0, 6.0])],
    )
    second_box = SimpleNamespace(
        cls=[1],
        conf=[0.17],
        xyxy=[SimpleNamespace(tolist=lambda: [0.0, 1.0, 3.0, 4.0])],
    )
    model = lambda _image, **_kwargs: [SimpleNamespace(boxes=[box, second_box])]
    model.names = {0: "pothole", 1: "garbage", 2: "waterlogging", 3: "streetlight"}
    monkeypatch.setattr(AIService, "_yolo_loaded", True)
    monkeypatch.setattr(AIService, "_yolo_model", model)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")

    result = AIService.detect_objects_yolo(image_bytes.getvalue())

    assert result["available"] is True
    assert result["model"] == "custom-civic-yolov8"
    assert result["detections"] == [
        {"above_threshold": True, "class_id": 0, "label": "pothole", "fusion_category": "Pothole/Road Damage", "confidence": 0.91, "bbox_xyxy": [1.0, 2.0, 7.0, 6.0]},
        {"above_threshold": False, "class_id": 1, "label": "garbage", "fusion_category": "Garbage", "confidence": 0.17, "bbox_xyxy": [0.0, 1.0, 3.0, 4.0]},
    ]
    # Low-scoring boxes are reported but excluded from category voting.
    assert result["confident_detection_count"] == 1


def test_yolo_empty_background_response_is_valid(monkeypatch):
    model = lambda _image, **_kwargs: [SimpleNamespace(boxes=[])]
    model.names = {0: "pothole"}
    monkeypatch.setattr(AIService, "_yolo_loaded", True)
    monkeypatch.setattr(AIService, "_yolo_model", model)
    monkeypatch.setattr("app.services.ai_service.settings.yolo_model_path", "/tmp/custom.pt")
    image_bytes = BytesIO()
    Image.new("RGB", (8, 8), color="white").save(image_bytes, format="PNG")
    result = AIService.detect_objects_yolo(image_bytes.getvalue())
    assert result["available"] is True
    assert result["detections"] == []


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


def test_tflite_suppresses_non_civic_person_status_class(monkeypatch):
    class FakeInterpreter:
        def get_input_details(self):
            return [{"index": 0, "shape": np.array([1, 224, 224, 3]), "dtype": np.float32}]

        def get_output_details(self):
            return [{"index": 1}]

        def set_tensor(self, _index, _tensor):
            pass

        def invoke(self):
            pass

        def get_tensor(self, _index):
            return np.array([[0.02, 0.03, 0.04, 0.91]], dtype=np.float32)

    image_bytes = BytesIO()
    Image.new("RGB", (16, 16), color="white").save(image_bytes, format="PNG")
    monkeypatch.setattr(AIService, "_tflite_loaded", True)
    monkeypatch.setattr(AIService, "_tflite_interpreter", FakeInterpreter())
    monkeypatch.setattr(AIService, "_tflite_labels", ["pothole", "Trash", "Flood", "Homeless_people"])

    result = AIService.classify_image(image_bytes.getvalue())

    assert result["available"] is True
    assert result["category"] is None
    assert result["fusion_category"] is None
    assert result["confidence"] is None
    assert result["suppressed_non_civic_output"] is True
    assert "Homeless_people" not in repr(result)


def test_ai_endpoint(client, citizen_headers):
    response = client.post(
        "/api/v1/reports/analyze-ai",
        json={"text": "Severe waterlogging and flooding after rains"},
        headers=citizen_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert "processing_time_ms" in response.json()
    assert "suggested_category" in response.json()
    assert "primary_source" in response.json()


def test_ai_endpoint_passes_multipart_image_to_analysis(client, citizen_headers, sample_image_bytes, monkeypatch):
    received = {}

    def analyze_report(*, text=None, image_source=None):
        received["text"] = text
        received["image_source"] = image_source
        return {
            "suggested_category": None,
            "primary_source": "none",
            "model_agreement": "unavailable",
            "uncertainty": True,
            "available_models": {"nlp": "not_requested", "tflite": "unavailable", "yolo": "unavailable"},
            "processing_time_ms": 0.5,
        }

    monkeypatch.setattr(AIService, "analyze_report", analyze_report)
    response = client.post(
        "/api/v1/reports/analyze-ai",
        data={"text": "Drain is blocked"},
        files={"image": ("issue.jpg", sample_image_bytes, "image/jpeg")},
        headers=citizen_headers,
    )

    assert response.status_code == status.HTTP_200_OK
    assert received == {"text": "Drain is blocked", "image_source": sample_image_bytes}


def test_ai_endpoint_rejects_invalid_image_before_model_analysis(client, citizen_headers, monkeypatch):
    def should_not_run(**_kwargs):
        raise AssertionError("AI inference must not run for invalid image bytes")

    monkeypatch.setattr(AIService, "analyze_report", should_not_run)
    response = client.post(
        "/api/v1/reports/analyze-ai",
        files={"image": ("issue.jpg", b"not an image", "image/jpeg")},
        headers=citizen_headers,
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert "not a valid, readable image" in response.json()["detail"]


def test_model_status_reports_available_assets(client):
    response = client.get("/api/v1/ai/models")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["image_classifier"]["available"] is True
    if (Path(__file__).resolve().parents[2] / "ai/models/civic_nlp_xlm_roberta_v1").is_dir():
        assert data["text_classifier"]["available"] is True
        assert data["text_classifier"]["status"] == "available"
    else:
        assert data["text_classifier"]["available"] is False
        assert "not found" in data["text_classifier"]["error"]
    import importlib.util

    if importlib.util.find_spec("ultralytics") is None:
        assert data["object_detector"]["available"] is False
        assert "ultralytics" in data["object_detector"]["error"]
    else:
        # With the optional runtime installed, status must match actual loading.
        assert data["object_detector"]["status"] == (
            "available" if data["object_detector"]["available"] else "unavailable"
        )
    semantic = data["semantic_duplicate_detector"]
    assert semantic["model"] == "intfloat/multilingual-e5-small"
    assert semantic["status"] in {"available", "unavailable", "disabled"}
