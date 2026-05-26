# Punto 2 Final Sistemas Operativos

Aplicación FastAPI desplegable en EC2 que permite subir imágenes PNG/JPG/JPEG a un bucket S3 organizadas por usuario y consultar una URL prefirmada para acceder a la imagen.

## Endpoints

### POST `/upload-image`
Recibe:
- `username`: nombre del usuario.
- `image`: imagen PNG, JPG o JPEG.

Valida formato y extensión. Si es válido, guarda la imagen en S3 con la estructura:

```text
usuario/nombre_unico_imagen.ext
```

### GET `/image-url`
Recibe:
- `username`: nombre del usuario.
- `image_name`: nombre de la imagen guardada en S3.

Verifica que exista el usuario y la imagen. Retorna una URL prefirmada y la fecha de almacenamiento desde los metadatos del objeto en S3.

## Ejecutar localmente

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export BUCKET_NAME=nombre-de-tu-bucket-s3
export AWS_REGION=us-east-1
uvicorn main:app --reload
```

Abrir Swagger:

```text
http://127.0.0.1:8000/docs
```

## Despliegue en EC2 Ubuntu

### 1. Actualizar servidor

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-pip git unzip
```

### 2. Clonar repositorio

```bash
git clone https://github.com/Bostjansito/Punto2FINAL-SO.git
cd Punto2FINAL-SO
```

### 3. Crear entorno virtual e instalar dependencias

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Configurar credenciales de AWS

Opción recomendada: asignar a la instancia EC2 un IAM Role con permisos sobre S3.

Permisos mínimos sugeridos para el bucket:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:HeadObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::NOMBRE-DE-TU-BUCKET",
        "arn:aws:s3:::NOMBRE-DE-TU-BUCKET/*"
      ]
    }
  ]
}
```

Si no usas IAM Role, configura AWS CLI:

```bash
aws configure
```

### 5. Probar manualmente en EC2

```bash
export BUCKET_NAME=nombre-de-tu-bucket-s3
export AWS_REGION=us-east-1
uvicorn main:app --host 0.0.0.0 --port 8000
```

Abrir desde navegador:

```text
http://IP-PUBLICA-EC2:8000/docs
```

### 6. Configurar systemd

Editar `punto2-fastapi.service` y cambiar el bucket si hace falta.

```bash
sudo cp punto2-fastapi.service /etc/systemd/system/punto2-fastapi.service
sudo systemctl daemon-reload
sudo systemctl enable punto2-fastapi
sudo systemctl start punto2-fastapi
sudo systemctl status punto2-fastapi
```

Ver logs:

```bash
journalctl -u punto2-fastapi -f
```

## Capturas requeridas sugeridas

1. Swagger local con endpoint POST funcionando.
2. Swagger local con endpoint GET funcionando y mostrando URL prefirmada.
3. Bucket S3 mostrando carpeta del usuario y la imagen subida.
4. EC2 creada y corriendo.
5. Security Group con puerto 8000 abierto públicamente.
6. Clonación del repositorio e instalación en EC2.
7. Archivo `.service` creado/copiadado.
8. `systemctl status punto2-fastapi` activo.
9. Swagger público `http://IP-PUBLICA-EC2:8000/docs`.
10. Prueba POST desde Swagger público.
11. Prueba GET desde Swagger público.

