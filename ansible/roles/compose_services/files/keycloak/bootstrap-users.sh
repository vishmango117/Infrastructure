#!/usr/bin/env bash
# Creates, once, an administrator and the owner's regular account in each platform realm.
# Runs INSIDE the keycloak container (docker exec -i keycloak bash -s < this file); the secrets arrive as
# environment variables (never on a command line of the host, never printed). Existing users are skipped,
# so a re-run never resets a password the owner has changed.
#
# Needs: KC_ADMIN_USER, KC_ADMIN_PASSWORD (the bootstrap admin of master), KC_REALM_ADMIN_EMAIL, KC_OWNER_EMAIL,
# and one KC_PW_<REALM>_<ADMIN|USER> per user, REALM in MERIDIAN DATAPLATFORM HOMELAB.
set -euo pipefail

kcadm=/opt/keycloak/bin/kcadm.sh
cfg=/tmp/kcadm-bootstrap.config
trap 'rm -f "$cfg"' EXIT

"$kcadm" config credentials --config "$cfg" --server http://127.0.0.1:8080 --realm master \
  --user "$KC_ADMIN_USER" --password "$KC_ADMIN_PASSWORD" > /dev/null

user_exists() { # user_exists <realm> <username>
  local id
  id="$("$kcadm" get users --config "$cfg" -r "$1" -q "username=$2" -q exact=true --fields id --format csv --noquotes)"
  [ -n "$id" ]
}

ensure_user() { # ensure_user <realm> <username> <email> <password> <admin|user>
  local realm="$1" username="$2" email="$3" password="$4" kind="$5"
  if user_exists "$realm" "$username"; then
    echo "exists  $realm/$kind"
    return 0
  fi
  local actions='["UPDATE_PASSWORD"]'
  [ "$kind" = "admin" ] && actions='["CONFIGURE_TOTP","UPDATE_PASSWORD"]'
  "$kcadm" create users --config "$cfg" -r "$realm" -s "username=$username" -s "email=$email" \
    -s emailVerified=true -s enabled=true -s "requiredActions=$actions" > /dev/null
  "$kcadm" set-password --config "$cfg" -r "$realm" --username "$username" --new-password "$password" --temporary
  if [ "$kind" = "admin" ]; then
    "$kcadm" add-roles --config "$cfg" -r "$realm" --uusername "$username" --cclientid realm-management --rolename realm-admin
  fi
  echo "created $realm/$kind"
}

for realm in meridian dataplatform homelab; do
  upper="$(printf '%s' "$realm" | tr '[:lower:]' '[:upper:]')"
  admin_var="KC_PW_${upper}_ADMIN"
  user_var="KC_PW_${upper}_USER"
  : "${!admin_var:?$admin_var is required}" "${!user_var:?$user_var is required}"
  # meridian signs in by email, so its administrator's user name is the email address too.
  admin_name="realm-admin"
  [ "$realm" = "meridian" ] && admin_name="$KC_REALM_ADMIN_EMAIL"
  ensure_user "$realm" "$admin_name" "$KC_REALM_ADMIN_EMAIL" "${!admin_var}" admin
  ensure_user "$realm" "$KC_OWNER_EMAIL" "$KC_OWNER_EMAIL" "${!user_var}" user
done
