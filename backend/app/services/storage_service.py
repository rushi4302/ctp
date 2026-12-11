import os
import re
import uuid
import asyncio
import base64
import logging
from pathlib import Path
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.validators.image_validator import validate_image_content, validate_image_file

logger = logging.getLogger(__name__)


def _cloudinary_configured() -> bool:
    return all((
        settings.cloudinary_cloud_name.strip(),
        settings.cloudinary_api_key.strip(),
        settings.cloudinary_api_secret.strip(),
    ))


def _upload_to_cloudinary(data_uri: str, public_id: str) -> dict:
    import cloudinary
    from cloudinary.uploader import upload

    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )
    return upload(
        data_uri,
        public_id=public_id,
        folder="civic-reports",
        resource_type="image",
        overwrite=False,
        unique_filename=False,
    )


class StorageService:
    @staticmethod
    def get_upload_path() -> Path:
        upload_path = Path(settings.upload_dir).resolve()
        upload_path.mkdir(parents=True, exist_ok=True)
        return upload_path

    @staticmethod
    def sanitize_filename(filename: str) -> str:
        base = os.path.basename(filename)
        base = re.sub(r"\.{2,}", "_", base)
        sanitized = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
        return sanitized

    @classmethod
    async def save_upload(
        cls,
        file: UploadFile,
        max_size_bytes: int | None = None,
    ) -> dict:
        """
        Validates, saves the uploaded file locally, and returns metadata.
        Prevents directory traversal attacks.
        """
        max_size = max_size_bytes or settings.max_upload_size_bytes
        validate_image_file(file, max_size)

        # Read content
        content = await file.read()
        if len(content) > max_size:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {max_size / (1024 * 1024):.1f} MB.",
            )
        if len(content) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )
        validate_image_content(file, content)

        # Generate unique and safe filename
        original_sanitized = cls.sanitize_filename(file.filename or "upload.jpg")
        _, ext = os.path.splitext(original_sanitized.lower())
        unique_filename = f"{uuid.uuid4().hex}{ext}"

        cloudinary_values_present = any((
            settings.cloudinary_cloud_name.strip(),
            settings.cloudinary_api_key.strip(),
            settings.cloudinary_api_secret.strip(),
        ))
        if cloudinary_values_present and not _cloudinary_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Remote media storage is partially configured.",
            )

        if _cloudinary_configured():
            try:
                mime_type = file.content_type or "application/octet-stream"
                encoded = base64.b64encode(content).decode("ascii")
                uploaded = await asyncio.to_thread(
                    _upload_to_cloudinary,
                    f"data:{mime_type};base64,{encoded}",
                    Path(unique_filename).stem,
                )
                public_id = str(uploaded["public_id"])
                return {
                    "file_url": uploaded["secure_url"],
                    "file_name": f"cloudinary:{public_id}",
                    "original_filename": original_sanitized,
                    "file_path": "",
                    "file_type": file.content_type or f"image/{ext.lstrip('.')}",
                    "file_size": int(uploaded.get("bytes", len(content))),
                    "content_bytes": content,
                }
            except Exception as exc:
                # Provider exception text may contain request details. Log only
                # its class and HTTP status, never the credential-bearing
                # message or the configured API key/secret.
                provider_status = getattr(exc, "http_status", None)
                if not isinstance(provider_status, int):
                    provider_status = getattr(exc, "http_code", None)
                logger.error(
                    "Cloudinary upload failed (error_type=%s, http_status=%s)",
                    type(exc).__name__,
                    provider_status if isinstance(provider_status, int) else "unknown",
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Remote image storage is unavailable.",
                ) from None

        if settings.app_env.strip().lower() == "production":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Production image storage is not configured.",
            )

        upload_dir = cls.get_upload_path()
        target_path = (upload_dir / unique_filename).resolve()

        # Security check: Ensure target path remains within upload_dir (prevents traversal)
        if not str(target_path).startswith(str(upload_dir)):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid file path detected.",
            )

        try:
            with open(target_path, "wb") as f:
                f.write(content)
        except OSError as exc:
            try:
                target_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Uploaded image could not be stored.",
            ) from exc

        file_url = f"/uploads/{unique_filename}"

        return {
            "file_url": file_url,
            "file_name": unique_filename,
            "original_filename": original_sanitized,
            "file_path": str(target_path),
            "file_type": file.content_type or f"image/{ext.lstrip('.')}",
            "file_size": len(content),
            "content_bytes": content,
        }

    @classmethod
    def delete_file(cls, filename: str) -> bool:
        if filename.startswith("cloudinary:"):
            if not _cloudinary_configured():
                return False
            try:
                import cloudinary
                from cloudinary.uploader import destroy

                cloudinary.config(
                    cloud_name=settings.cloudinary_cloud_name,
                    api_key=settings.cloudinary_api_key,
                    api_secret=settings.cloudinary_api_secret,
                    secure=True,
                )
                result = destroy(filename.removeprefix("cloudinary:"), resource_type="image")
                return result.get("result") == "ok"
            except Exception:
                return False
        upload_dir = cls.get_upload_path()
        target_path = (upload_dir / filename).resolve()
        if str(target_path).startswith(str(upload_dir)) and target_path.exists():
            try:
                target_path.unlink()
                return True
            except OSError:
                return False
        return False
