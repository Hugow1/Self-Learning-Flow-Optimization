#!/usr/bin/env bash
# Validate the package with Home Assistant's own check_config (same version as the target HA).
set -euo pipefail
HA_VERSION="${HA_VERSION:-2026.11.1}"
cd "$(dirname "$0")/.."
rm -rf tmp-config && mkdir -p tmp-config
cp -r packages custom_templates tmp-config/
printf 'homeassistant:\n  packages: !include_dir_named packages\ndefault_config:\n' > tmp-config/configuration.yaml
out=$(uv run --no-project --python 3.14 --with "homeassistant==${HA_VERSION}" \
  hass --script check_config -c tmp-config --info all 2>&1 | grep -v "Attempting install")
if grep -q "Successful config" <<<"$out" && ! grep -qiE "Failed config|Invalid config" <<<"$out"; then
  echo "check_config: OK (HA ${HA_VERSION})"
else
  echo "$out" | grep -iE -A8 "fail|invalid|error" | head -60
  echo "check_config: FAILED"; exit 1
fi
