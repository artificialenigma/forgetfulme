#!/bin/sh
set -eu
umask 077
interval="${BACKUP_INTERVAL_SECONDS:-86400}"
retention="${BACKUP_RETENTION_DAYS:-14}"
keep="${BACKUP_KEEP_MIN:-7}"
case "$interval" in ''|*[!0-9]*) exit 1;; esac
case "$retention" in ''|*[!0-9]*) exit 1;; esac
case "$keep" in ''|*[!0-9]*) exit 1;; esac
[ "$interval" -ge 60 ] && [ "$retention" -ge 1 ] && [ "$keep" -ge 1 ]
backups="${BACKUP_DIR:-/backups}"

# Delete only this service's own scheduled backups (folders named like 20261221T081038Z)
# that are older than the retention period, and always keep the newest $keep of them so a
# long outage cannot wipe every backup. Manual folders and plain files are never touched.
prune() {
    pattern='[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z'
    find "$backups" -mindepth 1 -maxdepth 1 -type d -name "$pattern" | sort -r | tail -n +"$((keep + 1))" |
    while IFS= read -r dir; do
        if [ -n "$(find "$dir" -maxdepth 0 -mtime +"$retention")" ]; then
            rm -rf "$dir"
            echo "Removed expired scheduled backup: ${dir##*/}"
        fi
    done
}

if [ "${1:-}" = "--prune-only" ]; then
    prune
    exit 0
fi

mkdir -p "$backups"
while :; do
    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    staging="$backups/.pending-$stamp"
    mkdir "$staging"
    if pg_dump --format=custom --file="$staging/database.dump" && tar -czf "$staging/content.tar.gz" -C /data/content . && tar -czf "$staging/vault.tar.gz" -C /vault . && tar -czf "$staging/obsidian-config.tar.gz" -C /obsidian-config . && pg_restore --list "$staging/database.dump" >/dev/null; then
        mv "$staging" "$backups/$stamp"
        date -u +%s > "$backups/last-success"
        prune
        echo "Backup completed: $stamp"
    else
        rm -rf "$staging"
        echo "Backup failed; retrying in 60 seconds" >&2
        sleep 60
        continue
    fi
    sleep "$interval"
done
