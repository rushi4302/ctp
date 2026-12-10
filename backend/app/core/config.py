from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    # Application
    app_name: str
    app_version: str
    debug: bool = False
    app_env: str = "development"

    # Database
    database_url: str

    # JWT
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # CORS
    cors_origins: list[str] = [
        "http://localhost:5000",
        "http://127.0.0.1:5000",
        "http://localhost:5001",
        "http://127.0.0.1:5001",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ]

    # Storage
    upload_dir: str = "uploads"
    max_upload_size_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Location / Geofence (Civic Target Area: e.g. Pune Urban Region)
    civic_target_city: str = "Pune"
    civic_lat_min: float = 18.25
    civic_lat_max: float = 18.75
    civic_lon_min: float = 73.65
    civic_lon_max: float = 74.15
    location_discrepancy_threshold_meters: float = 500.0  # discrepancy between EXIF and submitted GPS

    # Email
    mail_username: str = ""
    mail_password: str = ""
    mail_from: str = ""
    mail_port: int = 587
    mail_server: str = "smtp.gmail.com"
    mail_from_name: str = "Civic Intelligence Platform"

    # Cloudinary
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    # Demonstration mode. When true (local demo environments only), records
    # explicitly flagged as fictional demonstration data are included in public
    # transparency statistics, the Civic Health Index and the public map, and
    # every response says so. Always forced off in production.
    public_stats_include_demo_data: bool = False
    # Accounts under this e-mail domain are fictional demo accounts created by
    # scripts/seed_demo_data.py; their submissions are flagged as demo data.
    demo_account_email_domain: str = "demo.civic.local"

    # AI
    ai_model_path: str = ""
    yolo_model_path: str = ""
    # Must match the custom checkpoint's ordered names; can be `pothole` for
    # the locally trained single-class milestone or the four civic classes.
    yolo_class_names: str = "pothole,garbage,waterlogging,streetlight"
    # Heuristic advisory cut-offs (not calibrated probabilities). Outputs below
    # them are still returned for transparency but do not vote for a category.
    yolo_min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    tflite_min_confidence: float = Field(default=0.6, ge=0.0, le=1.0)
    # Load available models in a background thread when the API starts so the
    # first citizen request does not pay the model-loading cost.
    ai_preload_models: bool = False
    semantic_duplicate_enabled: bool = False
    semantic_duplicate_model_path: str = ""
    # Provisional until calibrated against a separately labelled development set.
    semantic_duplicate_similarity_threshold: float = Field(default=0.86, ge=0.0, le=1.0)

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_mode(cls, value):
        # Some launch environments export DEBUG=release. Pydantic does not
        # interpret that as a boolean, so normalize the common build modes.
        if isinstance(value, str) and value.lower() in {"release", "production", "prod"}:
            return False
        if isinstance(value, str) and value.lower() in {"debug", "development", "dev"}:
            return True
        return value

    @field_validator("public_stats_include_demo_data")
    @classmethod
    def demo_data_never_public_in_production(cls, value: bool, info) -> bool:
        app_env = str(info.data.get("app_env", "development")).strip().lower()
        return False if app_env == "production" else value

    @field_validator("database_url")
    @classmethod
    def select_database_for_environment(cls, value: str, info) -> str:
        """Pin development to civic_db_test; permit only a separate production DB."""
        url = make_url(value)
        app_env = str(info.data.get("app_env", "development")).strip().lower()
        if app_env == "production":
            if not url.host or not url.database:
                raise ValueError("Production DATABASE_URL must identify a remote database")
            if url.host.lower() in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError("Production DATABASE_URL must not use a loopback database host")
            if url.database.lower() in {"civic_db", "civic_db_test"}:
                raise ValueError("Production DATABASE_URL cannot target civic_db or civic_db_test")
            query = dict(url.query)
            query["sslmode"] = "require"
            return url.set(
                drivername="postgresql+psycopg",
                query=query,
            ).render_as_string(hide_password=False)
        if not url.password:
            raise ValueError("DATABASE_URL must include a password for civic_user")
        return url.set(
            drivername="postgresql+psycopg",
            username="civic_user",
            host="127.0.0.1",
            port=5432,
            database="civic_db_test",
        ).render_as_string(hide_password=False)

    model_config = SettingsConfigDict(
        env_file=(
            str(Path(__file__).resolve().parent.parent.parent / ".env"),
            ".env",
        ),
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()
