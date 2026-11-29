# shellcheck shell=bash
# Сборка единого зашифрованного архива бэкапа БД (manifest + tar.gz.age).

# shellcheck source=scripts/lib/load-dotenv.sh
source "$(dirname "${BASH_SOURCE[0]}")/load-dotenv.sh"
# shellcheck source=scripts/lib/backup-paths.sh
source "$(dirname "${BASH_SOURCE[0]}")/backup-paths.sh"
# shellcheck source=scripts/lib/backup-sqlite.sh
source "$(dirname "${BASH_SOURCE[0]}")/backup-sqlite.sh"
# shellcheck source=scripts/lib/backup-postgres.sh
source "$(dirname "${BASH_SOURCE[0]}")/backup-postgres.sh"

# Создать tar.gz.age в DEST_DIR. В stdout — путь к архиву.
create_database_backup_archive() {
  local dest_dir="${1:-${WEB_CHAT_DB_BACKUP_DIR}}"
  local stamp="${2:-$(date -u +%Y%m%dT%H%M%SZ)}"
  local dump_format="${WEB_CHAT_PG_DUMP_FORMAT:-custom}"
  local include_generated="${WEB_CHAT_BACKUP_GENERATED:-0}"
  local include_uploads="${WEB_CHAT_BACKUP_UPLOADS:-0}"
  local age_recipient="${WEB_CHAT_BACKUP_AGE_RECIPIENT:-$(_load_env_key WEB_CHAT_BACKUP_AGE_RECIPIENT || true)}"

  if [[ "${WEB_CHAT_DB_BACKEND}" == "unknown" || -z "${DATABASE_URL:-}" ]]; then
    echo "DATABASE_URL не задан в .env" >&2
    return 1
  fi
  if [[ -z "${age_recipient}" ]]; then
    echo "WEB_CHAT_BACKUP_AGE_RECIPIENT не задан: резервные копии создаются только в зашифрованном виде." >&2
    return 1
  fi
  if ! command -v age >/dev/null 2>&1; then
    echo "Установите age для шифрования резервных копий." >&2
    return 1
  fi

  mkdir -p "${dest_dir}"

  local tmp plaintext_archive="" encrypted_tmp=""
  tmp="$(mktemp -d)"
  # shellcheck disable=SC2064
  trap 'rm -rf "${tmp}"; [[ -z "${plaintext_archive}" ]] || rm -f "${plaintext_archive}"; [[ -z "${encrypted_tmp}" ]] || rm -f "${encrypted_tmp}"' RETURN

  local sqlite_list="" backend="${WEB_CHAT_DB_BACKEND}"
  local pg_dump_path="" pg_dump_format="${dump_format}"
  local site_generated=0 site_uploads=0 backup_type="database"

  echo "Бэкап (${stamp}), backend=${backend}…" >&2

  if [[ "${backend}" == "postgresql" ]]; then
    backup_postgres_to "${tmp}/data/postgres" || return 1
    if [[ "${dump_format}" == "plain" ]]; then
      pg_dump_path="data/postgres/web_chat.sql.gz"
    else
      pg_dump_path="data/postgres/web_chat.dump"
    fi
  elif [[ "${backend}" == "sqlite" ]]; then
    if ! backup_sqlite_files_to "${tmp}/data/db"; then
      echo "Нет SQLite в data/db/" >&2
      return 1
    fi
    sqlite_list="$(find "${tmp}/data/db" -maxdepth 1 -name '*.sqlite' -printf '%f\n' 2>/dev/null | paste -sd, - || true)"
  else
    echo "Неподдерживаемый DATABASE_URL: ${DATABASE_URL}" >&2
    return 1
  fi

  if [[ "${include_generated}" == "1" && -d "${WEB_CHAT_ROOT}/data/generated" ]]; then
    mkdir -p "${tmp}/data"
    cp -a "${WEB_CHAT_ROOT}/data/generated" "${tmp}/data/generated"
    site_generated=1
    echo "  + data/generated" >&2
  fi
  if [[ "${include_uploads}" == "1" && -d "${WEB_CHAT_ROOT}/data/uploads" ]]; then
    mkdir -p "${tmp}/data"
    cp -a "${WEB_CHAT_ROOT}/data/uploads" "${tmp}/data/uploads"
    site_uploads=1
    echo "  + data/uploads" >&2
  fi
  local auth_secret="${AUTH_SECRET:-$(_load_env_key AUTH_SECRET || true)}"
  if [[ -z "${auth_secret}" || "${auth_secret}" == "change-me-generate-with-openssl-rand-hex-32" ]]; then
    echo "AUTH_SECRET отсутствует или оставлен шаблонным: отказ создавать неполный аварийный бэкап." >&2
    return 1
  fi
  mkdir -p "${tmp}/data/key-material"
  printf '%s\n' "${auth_secret}" >"${tmp}/data/key-material/auth-secret.txt"
  chmod 600 "${tmp}/data/key-material/auth-secret.txt"
  if [[ "${site_generated}" == "1" || "${site_uploads}" == "1" ]]; then
    backup_type="full"
  fi

  local hostname manifest
  hostname="$(hostname 2>/dev/null || echo unknown)"
  manifest="${tmp}/manifest.json"

  python3 - "${manifest}" "${stamp}" "${hostname}" "${WEB_CHAT_ROOT}" "${backend}" \
    "${backup_type}" "${sqlite_list}" "${pg_dump_path}" "${pg_dump_format}" \
    "${site_generated}" "${site_uploads}" <<'PY'
import json
import sys

(
    path,
    stamp,
    host,
    root,
    backend,
    backup_type,
    sqlite_csv,
    pg_dump,
    pg_fmt,
    site_gen,
    site_upl,
) = sys.argv[1:]
sqlite_files = [x for x in sqlite_csv.split(",") if x]
payload = {
    "app": "web-chat",
    "backup_version": 2,
    "backup_type": backup_type,
    "created_at_utc": stamp,
    "hostname": host,
    "root": root,
    "archive_format": "tar.gz",
    "encryption": "age",
    "database_backend": backend,
    "sqlite_files": sqlite_files,
    "site_files": {
        "generated": site_gen == "1",
        "uploads": site_upl == "1",
    },
}
if backend == "postgresql":
    payload["postgres_dump"] = pg_dump or "data/postgres/web_chat.dump"
    payload["postgres_dump_format"] = pg_fmt or "custom"
open(path, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
PY

  local archive_name archive_path
  archive_name="$(backup_archive_name "${stamp}")"
  archive_path="${dest_dir}/${archive_name}"
  plaintext_archive="${tmp}.${WEB_CHAT_DB_BACKUP_PREFIX}-${stamp}${WEB_CHAT_DB_BACKUP_EXT}"
  encrypted_tmp="${dest_dir}/.${archive_name}.tmp"

  tar -czf "${plaintext_archive}" -C "${tmp}" .
  age -r "${age_recipient}" -o "${encrypted_tmp}" "${plaintext_archive}"
  chmod 600 "${encrypted_tmp}"
  mv -f "${encrypted_tmp}" "${archive_path}"
  echo "Зашифрованный архив: ${archive_path} ($(wc -c <"${archive_path}") bytes)" >&2
  printf '%s\n' "${archive_path}"
}
