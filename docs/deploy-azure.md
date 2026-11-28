# Deploying Pyxis to Azure

Every push to `main` deploys Pyxis to **Azure Container Apps** once CI passes. Nothing deploys until
the repository variable `AZURE_DEPLOY_ENABLED` is `true`, so a fresh copy of the repo is safe. The
pipeline is `.github/workflows/deploy-azure.yml`, and the infrastructure is Bicep in `deploy/azure/`.

```mermaid
flowchart LR
  push[push to main] --> ci[CI: lint, types, API tests, demo in a browser]
  ci --> infra[infra.bicep: env, registry, Postgres]
  infra --> build[az acr build: api + web images, tagged with the commit]
  build --> apps[apps.bicep: roll both Container Apps]
  apps --> smoke[smoke test: /health + landing page]
```

| Piece | Azure resource | Notes |
| --- | --- | --- |
| Web (Next.js) | Container App `<prefix>-web` | `https://<prefix>-web.<env domain>`. The API URL is baked in at build time |
| API (FastAPI) | Container App `<prefix>-api` | Runs `alembic upgrade head` on start (`api/Dockerfile`). Liveness and readiness on `/health` |
| Database | PostgreSQL flexible server, Burstable B1ms, 32 GB | Database `app`, TLS required, reachable from Azure services only |
| Images | Azure Container Registry, Basic | Built in Azure (`az acr build`), so the runner needs no Docker |
| Logs | Log Analytics workspace | 30 days |

GitHub authenticates with **OpenID Connect**, so no Azure password is stored in GitHub.

## One-time setup (about 15 minutes)

This setup creates paid resources, so check with the account owner before you run it.

1. **Create a resource group and an identity GitHub can use.** Run this with the Azure CLI. Replace
   `<owner>/<repo>` with the repo that deploys, such as the organisers' repo.

   ```bash
   SUB=$(az account show --query id -o tsv)
   RG=pyxis-rg; LOCATION=westeurope; REPO=<owner>/<repo>
   az group create -n $RG -l $LOCATION
   APP=$(az ad app create --display-name pyxis-github-deploy --query appId -o tsv)
   az ad sp create --id $APP
   # Contributor on this resource group only (no role assignments are needed: the apps pull with registry credentials)
   az role assignment create --assignee $APP --role Contributor --scope /subscriptions/$SUB/resourceGroups/$RG
   # Trust GitHub Actions runs in the "production" environment of this repo
   az ad app federated-credential create --id $APP --parameters "{
     \"name\": \"github-production\",
     \"issuer\": \"https://token.actions.githubusercontent.com\",
     \"subject\": \"repo:$REPO:environment:production\",
     \"audiences\": [\"api://AzureADTokenExchange\"]
   }"
   echo "AZURE_CLIENT_ID=$APP  AZURE_TENANT_ID=$(az account show --query tenantId -o tsv)  AZURE_SUBSCRIPTION_ID=$SUB"
   ```

   Contributor alone can't register resource providers. If the first run reports one missing, run
   `az provider register -n Microsoft.App` (also `Microsoft.ContainerRegistry`,
   `Microsoft.DBforPostgreSQL` and `Microsoft.OperationalInsights`) once as the subscription owner.

2. **Create a GitHub environment.** Go to **Settings → Environments → New environment** and name it
   `production`. Optionally, add yourself as a required reviewer so every deploy waits for a click.

3. **Add the secrets.** They go under **Settings → Secrets and variables → Actions**, as repository
   or `production` environment secrets.

   | Secret | Required | What |
   | --- | --- | --- |
   | `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | yes | From step 1 |
   | `POSTGRES_ADMIN_PASSWORD` | yes | A long random password (`openssl rand -base64 24`) |
   | `BOC_CLIENT_ID`, `BOC_CLIENT_SECRET` | for the live sandbox | From developer.bankofcyprus.com → My Apps |
   | `JINIUS_API_BASE_URL`, `JINIUS_CLIENT_ID`, `JINIUS_CLIENT_SECRET` | for real Jinius | `https://api.integration.platform.cy` and the Developer keys |
   | `PARTNER_BOC_KEY`, `PARTNER_JINIUS_KEY` | recommended | Long random values. They protect `/partner/v1` |
   | `ANTHROPIC_API_KEY` | optional | Claude answers in the assistant (also set `ASSISTANT_ENGINE` below) |
   | `JCC_USERNAME`, `JCC_PASSWORD` | optional | JCC test gateway |

4. **Add the variables**, in the same place under **Variables**.

   | Variable | Example | What |
   | --- | --- | --- |
   | `AZURE_DEPLOY_ENABLED` | `true` | Turns the pipeline on |
   | `AZURE_RESOURCE_GROUP` | `pyxis-rg` | From step 1 |
   | `AZURE_LOCATION` | `westeurope` | Optional, defaults to `westeurope` |
   | `AZURE_NAME_PREFIX` | `pyxis` | Optional, 3–12 lowercase letters. It names the apps |
   | `AZURE_API_SETTINGS` | `{"MOCK_MODE":"false","BOC_STORY":"overlay","JINIUS_STORY":"overlay","PARTNER_AUTO_DECISION_S":"2"}` | Non-secret API settings as JSON. The default is `{"MOCK_MODE":"true"}`, the offline demo |

   The pipeline sets `CORS_ORIGINS`, `PUBLIC_WEB_URL`, `PUBLIC_API_URL` and `BOC_REDIRECT_URI` to
   the Container Apps URLs. Set any of them in `AZURE_API_SETTINGS` to override, for example with a
   custom domain.

5. **Run it.** Push to `main`, or start it by hand: **Actions → Deploy to Azure → Run workflow**.
   The run summary prints the web and API URLs.

6. **Register the bank callback.** Add `https://<prefix>-web.<env domain>/callback/boc` as a
   redirect URI on the Bank of Cyprus app. The bank refuses the consent redirect until you do.

## Day to day

- **Redeploy without tests:** **Run workflow** with *Skip CI* ticked. Use it only for a commit that
  has already passed.
- **Roll back:** run the workflow on an older commit. Images are tagged with the commit SHA, and
  `activeRevisionsMode: Single` swaps over in one step.
- **Logs:** `az containerapp logs show -n pyxis-api -g pyxis-rg --follow`.
- **Reset the demo:** `curl -X POST https://<prefix>-api.<env domain>/demo/reset`. This only works
  while `MOCK_MODE` or a demo story is on.
- **Cost:** a Burstable B1ms Postgres, two small always-on Container Apps (0.5 vCPU, 1 GiB) and a
  Basic registry come to tens of euros a month. Check the Azure pricing calculator for your region.
  To save money between demos, set `apiMinReplicas` and `webMinReplicas` in `apps.bicep` to `0`, or
  stop the Postgres server (`az postgres flexible-server stop`). Delete everything with
  `az group delete -n pyxis-rg`.
- **Hardening later:**
  - Move the apps and Postgres into a VNet and turn off public network access.
  - Pull images with a managed identity (`AcrPull`) instead of the registry admin user.
  - Move secrets to Key Vault references.
  - Put basic auth in front of the demo. The Lightsail setup's `DEMO_AUTH` lives in Caddy, which
    isn't part of this stack.

## Moving to the organisers' repository

The pipeline names no owner or repo, and everything account-specific lives in secrets and
variables. To transfer:

1. **Copy the full history, every branch and every tag.** Run this from a clean checkout:

   ```bash
   git clone --mirror git@github.com:AndrewTtofi/pyxis.git pyxis-mirror
   cd pyxis-mirror
   git push --mirror <new-repo-url>   # rewrites the new repo's refs: use it on an empty repo
   ```

   If the new repo already has commits, push branches instead, so nothing of theirs is overwritten:
   `git push <new-repo-url> 'refs/heads/*:refs/heads/*' --tags`.
2. **Set the new repo's default branch** to `main`.
3. **Redo setup steps 1–4 in the new repo.** The federated credential's `subject` must name the new
   `<owner>/<repo>`, and GitHub secrets don't travel with the code. Leave `AZURE_DEPLOY_ENABLED`
   unset until the secrets are in place.
4. **Check that Actions is allowed in the new repo or organisation** (Settings → Actions → General).
   The original repo's runs are blocked by the account's billing, not by the code.
5. **Update the links:** the clone URL in `README.md` is the only place that names this repo. If the
   web URL changes, also update the iOS `BOC_APP_RETURN_URLS`.
6. **Keep the licence.** Everything stays CC BY-SA 4.0 (`LICENSE`). Never commit `.env`; the new
   repo gets its secrets through step 3.
