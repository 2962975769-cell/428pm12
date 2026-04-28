#!/bin/bash

set -e

BACKUP_DIR="${BACKUP_DIR:-/backups}"
DB_NAME="${DB_NAME:-ordering_system}"
DB_USER="${DB_USER:-ordering_app_user}"
DB_HOST="${DB_HOST:-db}"
DB_PORT="${DB_PORT:-5432}"
REDIS_HOST="${REDIS_HOST:-redis}"
REDIS_PORT="${REDIS_PORT:-6379}"
REDIS_PASSWORD="${REDIS_PASSWORD:-}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
BACKUP_PREFIX="ordering_backup"

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DATE_DIR=$(date +"%Y%m%d")

mkdir -p "${BACKUP_DIR}/${DATE_DIR}"

log_message() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $1"
}

log_message "Starting backup process..."

DB_BACKUP_FILE="${BACKUP_DIR}/${DATE_DIR}/${BACKUP_PREFIX}_db_${TIMESTAMP}.sql.gz"
log_message "Backing up database to ${DB_BACKUP_FILE}"

PGPASSWORD="${DB_PASSWORD}" pg_dump \
    -h "${DB_HOST}" \
    -p "${DB_PORT}" \
    -U "${DB_USER}" \
    "${DB_NAME}" \
    --format=plain \
    --no-owner \
    --no-privileges | gzip > "${DB_BACKUP_FILE}"

log_message "Database backup completed: $(du -h ${DB_BACKUP_FILE} | cut -f1)"

REDIS_BACKUP_FILE="${BACKUP_DIR}/${DATE_DIR}/${BACKUP_PREFIX}_redis_${TIMESTAMP}.rdb"
log_message "Backing up Redis to ${REDIS_BACKUP_FILE}"

if [ -n "${REDIS_PASSWORD}" ]; then
    redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" -a "${REDIS_PASSWORD}" --no-auth-warning BGSAVE
else
    redis-cli -h "${REDIS_HOST}" -p "${REDIS_PORT}" BGSAVE
fi

sleep 2

if [ -f "/data/dump.rdb" ]; then
    cp "/data/dump.rdb" "${REDIS_BACKUP_FILE}"
    log_message "Redis backup completed: $(du -h ${REDIS_BACKUP_FILE} | cut -f1)"
else
    log_message "Warning: Redis dump file not found"
fi

log_message "Creating backup info file..."
BACKUP_INFO="${BACKUP_DIR}/${DATE_DIR}/backup_info_${TIMESTAMP}.json"

cat > "${BACKUP_INFO}" << EOF
{
    "timestamp": "$(date -Iseconds)",
    "backup_type": "full",
    "components": {
        "database": {
            "file": "${DB_BACKUP_FILE}",
            "size_bytes": $(stat -c%s "${DB_BACKUP_FILE}" 2>/dev/null || echo 0)
        },
        "redis": {
            "file": "${REDIS_BACKUP_FILE}",
            "size_bytes": $(stat -c%s "${REDIS_BACKUP_FILE}" 2>/dev/null || echo 0)
        }
    },
    "retention_days": ${RETENTION_DAYS}
}
EOF

log_message "Cleaning up old backups (older than ${RETENTION_DAYS} days)..."

find "${BACKUP_DIR}" -type f -name "*.sql.gz" -mtime +${RETENTION_DAYS} -delete 2>/dev/null || true
find "${BACKUP_DIR}" -type f -name "*.rdb" -mtime +${RETENTION_DAYS} -delete 2>/dev/null || true
find "${BACKUP_DIR}" -type f -name "backup_info_*.json" -mtime +${RETENTION_DAYS} -delete 2>/dev/null || true

find "${BACKUP_DIR}" -type d -empty -delete 2>/dev/null || true

log_message "Backup process completed successfully!"

echo "=== Backup Summary ==="
echo "Timestamp: ${TIMESTAMP}"
echo "Database Backup: ${DB_BACKUP_FILE}"
echo "Redis Backup: ${REDIS_BACKUP_FILE}"
echo "===================="
