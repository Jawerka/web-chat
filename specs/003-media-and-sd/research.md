# Research: 003-media-and-sd

## Решение: два URL медиа

- **Decision**: `/media/asset/{id}` браузер; `/media/asset/{id}/llm` vision (JPEG/PNG, ужатый).
- **Rationale**: модель не тянет огромный оригинал; cookie не нужна с trusted IP.
- **Alternatives considered**: одно и то же URL (ломает vision по размеру/формату).

## Решение: img2img init с сервера

- **Decision**: сервер подставляет init из user-вложения; URL от модели игнорируется, если неверный.
- **Rationale**: модели часто галлюцинируют URL.
- **Alternatives considered**: доверять аргументу модели.

## Решение: шифрование gallery uploads

- **Decision**: AES-GCM, ключ `users.media_token`; нет авто-retention этих BLOB.
- **Rationale**: текущий стенд.
- **Alternatives considered**: plaintext как generated (отклонено для uploads gallery).
