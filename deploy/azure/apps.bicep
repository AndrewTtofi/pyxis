// Pyxis on Azure, part 2: the two Container Apps (docs/deploy-azure.md).
//   https://<prefix>-web.<env domain>  Next.js (NEXT_PUBLIC_API_URL baked in at build time)
//   https://<prefix>-api.<env domain>  FastAPI; runs `alembic upgrade head` on start (api/Dockerfile)
// Secrets arrive as secure parameters from GitHub and live as Container Apps secrets.
// CC BY-SA 4.0.

targetScope = 'resourceGroup'

param prefix string = 'pyxis'
param location string = resourceGroup().location

@description('Outputs of infra.bicep.')
param environmentName string
@description('The environment\'s default domain (infra.bicep output environmentDomain).')
param environmentDomain string
param acrName string
param postgresHost string
param postgresAdminUser string

@description('Full image references, e.g. <acr>.azurecr.io/pyxis-api:<sha>.')
param apiImage string
param webImage string

@secure()
param postgresAdminPassword string

@description('Plain (non-secret) API settings, e.g. MOCK_MODE, BOC_STORY, JINIUS_STORY.')
param apiSettings object = {}

@secure()
@description('Secret API settings as an object, e.g. {"BOC_CLIENT_SECRET": "..."}; empty values are skipped.')
param apiSecrets object = {}

@description('Replicas kept warm. 1 = no cold start (right for a live demo); 0 = scale to zero when idle (cheapest, the first request after a pause waits a few seconds).')
param apiMinReplicas int = 1
param webMinReplicas int = 1

resource env 'Microsoft.App/managedEnvironments@2024-03-01' existing = {
  name: environmentName
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

var webName = '${prefix}-web'
var apiName = '${prefix}-api'
var webUrl = 'https://${webName}.${environmentDomain}'
var apiUrl = 'https://${apiName}.${environmentDomain}'
var acrPassword = acr.listCredentials().passwords[0].value
var databaseUrl = 'postgresql+psycopg://${postgresAdminUser}:${uriComponent(postgresAdminPassword)}@${postgresHost}:5432/app?sslmode=require'

// Settings every deployment needs; apiSettings can override them (e.g. BOC_REDIRECT_URI for a custom domain).
var baseSettings = {
  CORS_ORIGINS: webUrl
  PUBLIC_WEB_URL: webUrl
  PUBLIC_API_URL: apiUrl
  BOC_REDIRECT_URI: '${webUrl}/callback/boc'
  UVICORN_PROXY_HEADERS: 'true'
  UVICORN_FORWARDED_ALLOW_IPS: '*'
}
var settings = union(baseSettings, apiSettings)

// Container Apps secret names must be lowercase letters, digits and dashes.
var secretKeys = filter(objectKeys(apiSecrets), k => !empty(string(apiSecrets[k])))
var appSecrets = [for k in secretKeys: {
  name: toLower(replace(k, '_', '-'))
  value: string(apiSecrets[k])
}]
var settingsEnv = [for k in objectKeys(settings): { name: k, value: string(settings[k]) }]
var secretsEnv = [for k in secretKeys: { name: k, secretRef: toLower(replace(k, '_', '-')) }]

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: apiName
  location: location
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        {
          server: acr.properties.loginServer
          username: acr.listCredentials().username
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: concat([
        { name: 'acr-password', value: acrPassword }
        { name: 'database-url', value: databaseUrl }
      ], appSecrets)
    }
    template: {
      containers: [
        {
          name: 'api'
          image: apiImage
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: concat([{ name: 'DATABASE_URL', secretRef: 'database-url' }], settingsEnv, secretsEnv)
          probes: [
            {
              type: 'Liveness'
              httpGet: { path: '/health', port: 8000 }
              initialDelaySeconds: 20
              periodSeconds: 30
            }
            {
              type: 'Readiness'
              httpGet: { path: '/health', port: 8000 }
              initialDelaySeconds: 10
              periodSeconds: 10
            }
          ]
        }
      ]
      scale: {
        minReplicas: apiMinReplicas
        maxReplicas: 2
      }
    }
  }
}

resource web 'Microsoft.App/containerApps@2024-03-01' = {
  name: webName
  location: location
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 3000
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        {
          server: acr.properties.loginServer
          username: acr.listCredentials().username
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        { name: 'acr-password', value: acrPassword }
      ]
    }
    template: {
      containers: [
        {
          name: 'web'
          image: webImage
          resources: { cpu: json('0.5'), memory: '1Gi' }
        }
      ]
      scale: {
        minReplicas: webMinReplicas
        maxReplicas: 2
      }
    }
  }
}

output webUrl string = webUrl
output apiUrl string = apiUrl
