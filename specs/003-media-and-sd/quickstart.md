# Quickstart: 003-media-and-sd

## Acceptance

1. `curl -sf http://127.0.0.1:8090/api/health` — поле `sd` на живом стенде `ok`.
2. `curl -sf -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8090/gallery` — `200` или `302`.
3. `curl -sf -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8090/gallery/uploads` — `200` или `302`.
4. Контракты `contracts/media-sd.md` существуют.
5. Код медиа/SD не менялся этой фичей.

Опционально с LAN: `curl -sf http://192.168.88.52:7860/sdapi/v1/sd-models` — не пустой JSON.
