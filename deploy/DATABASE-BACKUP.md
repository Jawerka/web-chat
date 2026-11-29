# Резервное копирование и восстановление БД

Единый каталог: **`data/backups/database/`** (на сервере: `WEB_CHAT_DB_BACKUP_DIR`, например `/var/backups/web-chat/database`).

Каждый запуск создаёт **один зашифрованный** архив `web-chat-db-<UTC-stamp>.tar.gz.age`. Хранится не более **3** архивов (ротация при каждом новом бэкапе). Старые имена `web-chat-backup-*` / `web-chat-pg-backup-*` и прежние `.tar.gz` по-прежнему видны в `--list` для восстановления.

Шифрование выполняется через [`age`](https://github.com/FiloSottile/age). Установите его на сервере (`apt install age`) и задайте публичный recipient `WEB_CHAT_BACKUP_AGE_RECIPIENT` в `.env`. Без recipient и `AUTH_SECRET` скрипт откажется создавать backup. Архив содержит БД, выбранные файлы, manifest и отдельную копию `AUTH_SECRET`; содержимое защищено age целиком. Приватный identity храните офлайн или в другом защищённом месте, никогда в каталоге проекта/backup или Git. Для восстановления передайте его отдельно:

```bash
./scripts/restore-database.sh --identity /secure/offline/web-chat-backup-age.txt --yes
```

При ротации recipient старые identity нужны для чтения архивов, созданных до смены ключа. Сохраните соответствующие identity как минимум на срок хранения backup.

## Бэкап

```bash
# Только PostgreSQL (production)
./scripts/backup-database.sh

# БД + файлы на диске (generated, uploads) в том же архиве
WEB_CHAT_BACKUP_GENERATED=1 WEB_CHAT_BACKUP_UPLOADS=1 ./scripts/backup-all.sh
```

Production:

```bash
./deploy/backup-database.sh
# полный (БД + uploads; generated добавляется отдельно):
./deploy/backup-data.sh
# включить также generated:
WEB_CHAT_BACKUP_GENERATED=1 ./deploy/backup-data.sh
```

Переменные:

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `WEB_CHAT_DB_BACKUP_DIR` | `data/backups/database` | Каталог архивов |
| `WEB_CHAT_DB_BACKUP_KEEP` | `3` | Сколько архивов хранить |
| `WEB_CHAT_PG_DUMP_FORMAT` | `custom` | `custom` (`.dump`) или `plain` (`.sql.gz`) |
| `WEB_CHAT_BACKUP_GENERATED` | `0` | Включить `data/generated/` в архив |
| `WEB_CHAT_BACKUP_UPLOADS` | `0` в `backup-all.sh`, `1` в production `backup-data.sh` | Включить `data/uploads/` в архив |

Зашифрованный архив создаётся во временном каталоге с правами только для владельца
процесса и атомарно перемещается в backup-каталог после завершения `age`. В backup
каталог никогда не записывается незашифрованный tar.gz.

Cron (ежедневно в 03:00):

```cron
0 3 * * * root cd /opt/web-chat && ./scripts/backup-database.sh >> /var/log/web-chat-backup.log 2>&1
```

## Восстановление

**Остановите приложение** перед восстановлением.

```bash
systemctl stop web-chat

./scripts/restore-database.sh --list
./scripts/restore-database.sh --identity /secure/offline/web-chat-backup-age.txt --yes
./scripts/restore-database.sh --index 2 --identity /secure/offline/web-chat-backup-age.txt --yes
./scripts/restore-database.sh --stamp 20260523T120000Z --identity /secure/offline/web-chat-backup-age.txt --yes
```

Перед восстановлением создаётся **страховочный бэкап** текущей БД (если не указано `--no-safety-backup`).

`restore-database.sh` восстанавливает **только базу данных**. Файлы `data/generated/` и `data/uploads/` из полного архива (`backup_type: full`) при необходимости расшифруйте и распакуйте вручную:

```bash
mkdir -p /tmp/restore-inspect
age -d -i /secure/offline/web-chat-backup-age.txt -o /tmp/restore-inspect.tar.gz web-chat-db-….tar.gz.age
tar -xzf /tmp/restore-inspect.tar.gz -C /tmp/restore-inspect data/generated data/uploads
```

Если требуется восстановить `AUTH_SECRET`, извлеките его отдельно из расшифрованного
архива и перенесите в защищённый `.env` вручную. Не выводите значение в логи и не
сохраняйте его в репозитории:

```bash
tar -xOf /tmp/restore-inspect.tar.gz ./data/key-material/auth-secret.txt
```

## Содержимое архива (manifest v2)

```json
{
  "app": "web-chat",
  "backup_version": 2,
  "backup_type": "database",
  "encryption": "age",
  "database_backend": "postgresql",
  "postgres_dump": "data/postgres/web_chat.dump",
  "postgres_dump_format": "custom",
  "site_files": { "generated": false, "uploads": false }
}
```

Файлы:

```
manifest.json
data/postgres/web_chat.dump     # PostgreSQL (custom)
data/db/*.sqlite                # только при backend=sqlite в .env
data/generated/                 # опционально (backup_type=full)
data/uploads/                   # опционально (backup_type=full)
data/key-material/auth-secret.txt # AUTH_SECRET, внутри зашифрованного архива
```

## Эксплуатация

- Не запускайте `backup-database.sh` и `restore-database.sh` одновременно.
- Перед restore скрипт останавливает `web-chat` через systemctl.
- **Postgres:** на production предпочитайте `~/.pgpass` вместо пароля в окружении.

## См. также

- [POSTGRES.md](POSTGRES.md) — установка Postgres, ETL
- [DEPLOY.md](DEPLOY.md) — общая эксплуатация
- [data/db/README.md](../data/db/README.md) — dev SQLite
