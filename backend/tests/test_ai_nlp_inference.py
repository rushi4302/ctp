from pathlib import Path

import pytest

from app.services.ai_service import AIService


MODEL_DIR = Path(__file__).resolve().parents[2] / "ai/models/civic_nlp_xlm_roberta_v1"
PROMPTS = [
    ("Pothole", "A deep pothole has opened in the road and drivers are swerving around it."),
    ("Pothole", "सड़क पर गहरा गड्ढा है और वाहन उसे बचाकर निकल रहे हैं।"),
    ("Pothole", "Road par deep gaddha hai aur drivers usse bachkar ja rahe hain."),
    ("Garbage", "Uncollected rubbish is piling up near the bins and attracting flies."),
    ("Garbage", "डिब्बों के पास कचरा जमा है और मक्खियाँ आ रही हैं।"),
    ("Garbage", "Bins ke paas kachra jama hai aur flies aa rahi hain."),
    ("Streetlight", "The streetlight outside the building has been out for a week."),
    ("Streetlight", "इमारत के बाहर की स्ट्रीट लाइट एक हफ्ते से बंद है।"),
    ("Streetlight", "Building ke bahar streetlight ek hafte se band hai."),
    ("Drainage / Sewage", "Sewage is overflowing from the blocked drain onto the footpath."),
    ("Drainage / Sewage", "जाम नाली से सीवर का पानी फुटपाथ पर बह रहा है।"),
    ("Drainage / Sewage", "Blocked naali se sewage footpath par overflow ho raha hai."),
    ("Flooding / Waterlogging", "Rainwater has collected across the road and is not draining."),
    ("Flooding / Waterlogging", "सड़क पर बारिश का पानी जमा है और निकल नहीं रहा।"),
    ("Flooding / Waterlogging", "Road par rainwater jama hai aur drain nahi ho raha."),
    ("Road damage", "The asphalt is cracked and broken across this stretch of road."),
    ("Road damage", "इस हिस्से में सड़क का डामर टूटा है और दरारें हैं।"),
    ("Road damage", "Is road stretch par asphalt toot gaya hai aur cracks hain."),
    ("Other civic issues", "The public bench is broken and the park gate does not close."),
    ("Other civic issues", "सार्वजनिक बेंच टूटी है और पार्क का गेट बंद नहीं होता।"),
    ("Other civic issues", "Public bench broken hai aur park ka gate band nahi hota."),
]


@pytest.mark.skipif(not MODEL_DIR.is_dir(), reason="Local fine-tuned NLP checkpoint is not present")
def test_real_xlm_classifier_runs_for_all_categories_and_languages():
    AIService._nlp_loaded = False
    AIService._nlp_model = None
    AIService._nlp_tokenizer = None
    AIService._nlp_load_error = None
    allowed = {
        "Pothole/Road Damage", "Garbage", "Streetlight Issue", "Drainage Problem",
        "Flooding / Waterlogging", "Other",
    }
    for _expected_label, text in PROMPTS:
        result = AIService.classify_text(text)
        assert result["available"] is True
        assert result["category"] in allowed
        assert 0.0 <= result["confidence"] <= 1.0
        assert len(result["class_predictions"]) == 7
        assert result["model"] == "xlm-roberta"


@pytest.mark.skipif(not MODEL_DIR.is_dir(), reason="Local fine-tuned NLP checkpoint is not present")
def test_real_nlp_prediction_is_returned_through_fastapi(client, citizen_headers):
    response = client.post(
        "/api/v1/reports/analyze-ai",
        json={"text": "सड़क पर गहरा गड्ढा है और वाहन उसे बचाकर निकल रहे हैं।"},
        headers=citizen_headers,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["nlp_prediction"]["available"] is True
    assert payload["recommended_category"] is not None
    assert payload["available_models"]["nlp"] == "available"
    assert payload["confidence_calibrated"] is False
