# Deploy (single VM, AWS Lightsail)

Everything runs in Docker on one Ubuntu instance: Caddy (HTTPS) → Next.js + FastAPI, with Postgres
in a private container. Files: `deploy/compose.prod.yml`, `deploy/Caddyfile`, `deploy/*.sh`.

```
https://DOMAIN/        -> web (Next.js)
https://DOMAIN/api/... -> api (FastAPI, /api prefix stripped; docs at /api/docs)
```

## 1. Create the instance (Lightsail console)

1. **Create instance** → Linux/Unix → OS only → latest **Ubuntu LTS**.
2. Plan: **2 GB RAM or more** (the setup script adds 4 GB swap for the Next.js build).
3. Download or choose an SSH key pair.
4. **Networking** tab:
   - Attach a **static IP** (otherwise the IP changes on reboot and the TLS cert breaks).
   - IPv4 firewall: allow **SSH 22**, **HTTP 80**, **HTTPS 443**. Restrict SSH to your IP if you can.

## 2. Pick a hostname

- Your own domain: create an A record → the static IP, e.g. `app.example.com`.
- Or no domain: `<static-ip-with-dashes>.sslip.io` (e.g. `3-120-10-20.sslip.io`) resolves to that IP.

Caddy obtains a Let's Encrypt certificate on first request; ports 80 and 443 must be open.

## 3. One-time server setup

```bash
chmod 600 ~/.ssh/lightsail.pem
ssh -i ~/.ssh/lightsail.pem ubuntu@<static-ip> 'bash -s' < deploy/setup-server.sh
```

## 4. Put secrets on the server (never in git)

```bash
cp deploy/.env.prod.example /tmp/app.env      # fill in DOMAIN, POSTGRES_PASSWORD, keys
scp -i ~/.ssh/lightsail.pem /tmp/app.env ubuntu@<static-ip>:app/.env
ssh -i ~/.ssh/lightsail.pem ubuntu@<static-ip> 'chmod 600 ~/app/.env'
rm /tmp/app.env
```

## 5. Deploy (and every redeploy)

```bash
DEPLOY_HOST=ubuntu@<static-ip> DEPLOY_KEY=~/.ssh/lightsail.pem deploy/deploy.sh
```

It rsyncs the working tree (excluding `.git`, `.env*`, build artefacts), then runs
`docker compose up -d --build`. Migrations run automatically when the api container starts.

Check: `https://DOMAIN/` shows API status `ok` and Database `up`.

## Operations

```bash
ssh -i ~/.ssh/lightsail.pem ubuntu@<static-ip>
cd ~/app
docker compose -f deploy/compose.prod.yml --env-file .env ps
docker compose -f deploy/compose.prod.yml --env-file .env logs -f api
docker compose -f deploy/compose.prod.yml --env-file .env restart api   # after editing .env
docker compose -f deploy/compose.prod.yml --env-file .env exec db psql -U app
```

Changing `.env` needs a `restart` (or `up -d`) of the affected service; `NEXT_PUBLIC_*` values are
baked in at build time, so they need a rebuild.

## Secrets and where they live

| Secret | Where | Notes |
| --- | --- | --- |
| SSH key (`.pem`) | your laptop, `chmod 600` | from Lightsail → Account → SSH keys |
| `POSTGRES_PASSWORD` | server `~/app/.env` | `openssl rand -hex 24` |
| `BOC_CLIENT_ID` / `BOC_CLIENT_SECRET` | server `~/app/.env` | BoC developer portal app |
| `BOC_REDIRECT_URI` | server `~/app/.env` + BoC app config | `https://DOMAIN/callback/boc`, must match exactly |
| `JINIUS_API_KEY` | server `~/app/.env` | Jinius account settings |
| `LLM_API_KEY` (+ watsonx vars) | server `~/app/.env` | |

Nothing needs to be set in GitHub: CI only lints and tests, and deploys are run from a laptop.

## Tear down after the event

Lightsail → delete the instance **and release the static IP** (an unattached static IP is billed).
