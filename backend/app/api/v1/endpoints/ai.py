from fastapi import APIRouter

from app.core.config import settings
from app.services.ai_service import AIService
from app.services.semantic_duplicate_service import SemanticDuplicateService

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/models", summary="Report actual classifier availability")
def model_status():
    image_available = AIService.load_tflite_model()
    text_available = AIService.load_nlp_model()
    object_detection_available = AIService.load_yolo_model()
    return {
        "image_classifier": {
            "available": image_available,
            "model": "civic_tflite",
            "model_name": "civic_tflite",
            "model_version": None,
            "status": "available" if image_available else "unavailable",
            "error": AIService._tflite_load_error,
        },
        "text_classifier": {
            "available": text_available,
            "model": "xlm-roberta",
            "model_name": "xlm-roberta",
            "model_version": None,
            "status": "available" if text_available else "unavailable",
            "error": AIService._nlp_load_error,
        },
        "object_detector": {
            "available": object_detection_available,
            "model": "yolov8n",
            "model_name": (
                "custom-civic-yolov8"
                if AIService._yolo_model is not None and settings.yolo_model_path.strip()
                else "yolov8n-pretrained-generic"
            ),
            "model_version": None,
            "status": "available" if object_detection_available else "unavailable",
            "error": AIService._yolo_load_error,
        },
        "semantic_duplicate_detector": SemanticDuplicateService.model_status(),
    }
