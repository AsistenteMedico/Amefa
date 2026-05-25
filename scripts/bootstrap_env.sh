#!/usr/bin/env bash

set -euo pipefail

new_hex_secret() {
    od -An -N48 -tx1 /dev/urandom | tr -d '[:space:]'
}

get_env_value() {
    local env_file="$1"
    local key="$2"

    grep -E "^${key}=" "$env_file" | head -n 1 | cut -d= -f2- | tr -d '\r'
}

upsert_env_value() {
    local env_file="$1"
    local key="$2"
    local value="$3"
    local tmp_file

    tmp_file="$(mktemp)"
    awk -v key="$key" -v value="$value" '
        BEGIN { updated = 0 }
        index($0, key "=") == 1 {
            if (!updated) {
                print key "=" value
                updated = 1
            }
            next
        }
        { print }
        END {
            if (!updated) {
                print key "=" value
            }
        }
    ' "$env_file" > "$tmp_file"
    mv "$tmp_file" "$env_file"
}

ensure_jwt_secrets() {
    local env_file="$1"
    local jwt_secret
    local previous_secret
    local changed=0

    if [[ ! -f "$env_file" ]]; then
        echo "[ERROR] Missing env file: $env_file"
        return 1
    fi

    jwt_secret="$(get_env_value "$env_file" "JWT_SECRET")"
    if [[ -z "$jwt_secret" || "$jwt_secret" == "CHANGE_ME_SECRET" ]]; then
        jwt_secret="$(new_hex_secret)"
        upsert_env_value "$env_file" "JWT_SECRET" "$jwt_secret"
        echo "[OK] JWT_SECRET generated automatically"
        changed=1
    fi

    previous_secret="$(get_env_value "$env_file" "JWT_PREVIOUS_SECRET")"
    if [[ -z "$previous_secret" || "$previous_secret" == "CHANGE_ME_PREVIOUS_SECRET" || "$previous_secret" == "$jwt_secret" ]]; then
        while :; do
            previous_secret="$(new_hex_secret)"
            [[ "$previous_secret" != "$jwt_secret" ]] && break
        done
        upsert_env_value "$env_file" "JWT_PREVIOUS_SECRET" "$previous_secret"
        echo "[OK] JWT_PREVIOUS_SECRET generated automatically"
        changed=1
    fi

    if [[ "$changed" -eq 0 ]]; then
        echo "[OK] JWT secrets already configured"
    fi
}