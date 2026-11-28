#!/bin/sh
# Builds Alertmanager's config from alertmanager.yml and starts it (docs/monitoring.md).
# - Always: every alert goes to the local logger.
# - ALERT_SLACK_WEBHOOK_URL set: also Slack (ALERT_SLACK_CHANNEL, default #pyxis-alerts).
# - ALERT_EMAIL_TO + ALERT_SMTP_HOST set: also email (ALERT_EMAIL_FROM, ALERT_SMTP_USER,
#   ALERT_SMTP_PASSWORD optional).
# Secrets are written to files readable only by this process and referenced with *_file, so
# they never appear in the rendered config or on Alertmanager's status page.
set -eu
umask 077
dir=/tmp/pyxis-am
mkdir -p "$dir"
cfg="$dir/alertmanager.yml"
routes="$dir/routes.yml"
receivers="$dir/receivers.yml"
: >"$routes"
: >"$receivers"

# YAML single-quoted scalar
q() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/''/g")"; }

if [ -n "${ALERT_SLACK_WEBHOOK_URL:-}" ]; then
  printf '%s' "$ALERT_SLACK_WEBHOOK_URL" >"$dir/slack_url"
  cat >>"$routes" <<EOF
    - receiver: slack
      continue: true
EOF
  cat >>"$receivers" <<EOF
  - name: slack
    slack_configs:
      - api_url_file: $dir/slack_url
        channel: $(q "${ALERT_SLACK_CHANNEL:-#pyxis-alerts}")
        send_resolved: true
        title: '{{ .CommonAnnotations.summary }}'
        text: '{{ range .Alerts }}{{ .Annotations.description }}{{ "\n" }}{{ end }}'
EOF
  echo "start.sh: Slack receiver on"
fi

if [ -n "${ALERT_EMAIL_TO:-}" ] && [ -n "${ALERT_SMTP_HOST:-}" ]; then
  cat >>"$routes" <<EOF
    - receiver: email
      continue: true
EOF
  {
    echo "  - name: email"
    echo "    email_configs:"
    echo "      - to: $(q "$ALERT_EMAIL_TO")"
    echo "        from: $(q "${ALERT_EMAIL_FROM:-$ALERT_EMAIL_TO}")"
    echo "        smarthost: $(q "$ALERT_SMTP_HOST")"
    echo "        send_resolved: true"
    if [ -n "${ALERT_SMTP_USER:-}" ]; then
      echo "        auth_username: $(q "$ALERT_SMTP_USER")"
      printf '%s' "${ALERT_SMTP_PASSWORD:-}" >"$dir/smtp_password"
      echo "        auth_password_file: $dir/smtp_password"
    fi
  } >>"$receivers"
  echo "start.sh: email receiver on"
fi

sed -e "/# @extra-routes/r $routes" -e "/# @extra-receivers/r $receivers" \
  /etc/alertmanager/alertmanager.yml >"$cfg"

exec /bin/alertmanager --config.file="$cfg" --storage.path=/alertmanager "$@"
