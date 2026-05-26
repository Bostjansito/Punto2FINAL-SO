import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

import boto3
from botocore.exceptions import ClientError
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Final SO - Punto 2",
    description="API FastAPI para subir imágenes a S3 por usuario y generar URL prefirmada.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BUCKET_NAME = os.getenv("BUCKET_NAME")
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
PRESIGNED_URL_EXPIRE_SECONDS = int(os.getenv("PRESIGNED_URL_EXPIRE_SECONDS", "3600"))

ALLOWED_CONTENT_TYPES: Dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
}
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg"}

s3_client = boto3.client("s3", region_name=AWS_REGION)


def validate_bucket_config() -> None:
    if not BUCKET_NAME:
        raise HTTPException(
            status_code=500,
            detail="La variable de entorno BUCKET_NAME no está configurada.",
        )


def clean_username(username: str) -> str:
    username = username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="El nombre de usuario no puede estar vacío.")
    safe = "".join(c for c in username if c.isalnum() or c in ("-", "_", "."))
    if not safe:
        raise HTTPException(status_code=400, detail="El nombre de usuario no tiene caracteres válidos.")
    return safe


def validate_image(file: UploadFile) -> str:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Formato inválido. Solo se permiten imágenes PNG, JPG o JPEG.",
        )

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Extensión inválida. Solo se permiten archivos .png, .jpg o .jpeg.",
        )
    return suffix


def user_exists(username: str) -> bool:
    response = s3_client.list_objects_v2(
        Bucket=BUCKET_NAME,
        Prefix=f"{username}/",
        MaxKeys=1,
    )
    return response.get("KeyCount", 0) > 0


@app.get("/")
def root():
    return {"message": "API Punto 2 Final SO funcionando correctamente"}


@app.post("/upload-image", status_code=201)
async def upload_image(
    username: str = Form(..., description="Nombre del usuario"),
    image: UploadFile = File(..., description="Imagen PNG, JPG o JPEG"),
):
    """Recibe un usuario y una imagen, valida formato y la sube a S3 organizada por usuario."""
    validate_bucket_config()
    safe_username = clean_username(username)
    suffix = validate_image(image)

    original_name = Path(image.filename or f"image{suffix}").name
    unique_name = f"{uuid.uuid4().hex}_{original_name}"
    s3_key = f"{safe_username}/{unique_name}"
    uploaded_at = datetime.now(timezone.utc).isoformat()

    try:
        s3_client.upload_fileobj(
            image.file,
            BUCKET_NAME,
            s3_key,
            ExtraArgs={
                "ContentType": image.content_type,
                "Metadata": {
                    "username": safe_username,
                    "original-filename": original_name,
                    "uploaded-at": uploaded_at,
                },
            },
        )
    except ClientError as exc:
        raise HTTPException(status_code=500, detail=f"Error subiendo la imagen a S3: {exc}") from exc

    return {
        "message": "Imagen almacenada correctamente en S3.",
        "username": safe_username,
        "image_name": unique_name,
        "s3_key": s3_key,
        "bucket": BUCKET_NAME,
        "uploaded_at": uploaded_at,
    }


@app.get("/image-url")
def get_image_url(
    username: str,
    image_name: str,
):
    """Verifica usuario/imagen en S3 y retorna URL prefirmada más fecha de almacenamiento."""
    validate_bucket_config()
    safe_username = clean_username(username)
    image_name = Path(image_name.strip()).name

    if not image_name:
        raise HTTPException(status_code=400, detail="El nombre de la imagen no puede estar vacío.")

    try:
        if not user_exists(safe_username):
            raise HTTPException(
                status_code=404,
                detail=f"El usuario '{safe_username}' no existe en el bucket S3.",
            )

        s3_key = f"{safe_username}/{image_name}"
        head = s3_client.head_object(Bucket=BUCKET_NAME, Key=s3_key)

        presigned_url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": BUCKET_NAME, "Key": s3_key},
            ExpiresIn=PRESIGNED_URL_EXPIRE_SECONDS,
        )

        metadata = head.get("Metadata", {})
        stored_at = metadata.get("uploaded-at") or head["LastModified"].isoformat()

        return {
            "message": "Imagen encontrada correctamente.",
            "username": safe_username,
            "image_name": image_name,
            "s3_key": s3_key,
            "stored_at": stored_at,
            "last_modified_s3": head["LastModified"].isoformat(),
            "presigned_url_expires_in_seconds": PRESIGNED_URL_EXPIRE_SECONDS,
            "url": presigned_url,
        }

    except HTTPException:
        raise
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")
        if error_code in ("404", "NoSuchKey", "NotFound"):
            raise HTTPException(
                status_code=404,
                detail=f"La imagen '{image_name}' no existe para el usuario '{safe_username}'.",
            ) from exc
        raise HTTPException(status_code=500, detail=f"Error consultando S3: {exc}") from exc
