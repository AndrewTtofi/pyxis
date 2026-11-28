#!/usr/bin/env bash
# Writes the Terraform variables for a CI run as JSON (deploy-azure.yml). JSON, not -var flags or
# HCL, so a secret containing quotes or "${" is passed through untouched.
#   ci-tfvars.sh <output file>
# Reads: PREFIX, LOCATION, RG, API_SETTINGS (JSON object, may be empty), API_SECRETS (JSON object,
# values may be null or empty: those are dropped), ENABLE_MONITORING ("true" or anything else).
# CC BY-SA 4.0.
set -euo pipefail

out=${1:?usage: ci-tfvars.sh <output file>}
settings=${API_SETTINGS:-}
[ -n "$settings" ] || settings='{"MOCK_MODE":"true"}'
secrets=${API_SECRETS:-}
[ -n "$secrets" ] || secrets='{}'

if ! jq -e 'type == "object" and all(.[]; type == "string")' <<<"$settings" >/dev/null; then
  echo "::error::AZURE_API_SETTINGS must be a JSON object of strings, e.g. {\"MOCK_MODE\":\"true\"}"
  exit 1
fi

umask 077
jq -n \
  --arg prefix "${PREFIX:?}" \
  --arg location "${LOCATION:?}" \
  --arg rg "${RG:?}" \
  --argjson settings "$settings" \
  --argjson secrets "$secrets" \
  --argjson monitoring "$([ "${ENABLE_MONITORING:-}" = "true" ] && echo true || echo false)" \
  '{
     prefix: $prefix,
     location: $location,
     resource_group_name: $rg,
     create_resource_group: false,
     api_settings: $settings,
     api_secrets: ($secrets | with_entries(select(.value != null and .value != ""))),
     enable_monitoring: $monitoring
   }' >"$out"
