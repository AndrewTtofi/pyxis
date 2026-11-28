// Pyxis on Azure, part 1: the shared pieces the apps run on (docs/deploy-azure.md).
//   Log Analytics -> Container Apps environment (web + api run here, apps.bicep)
//   Azure Container Registry (the images)
//   Azure Database for PostgreSQL flexible server (Burstable B1ms) with database "app"
// Re-running it is safe: every resource is declared, nothing is recreated.
// CC BY-SA 4.0.

targetScope = 'resourceGroup'

@description('Short lowercase prefix for every resource name, e.g. "pyxis".')
@minLength(3)
@maxLength(12)
param prefix string = 'pyxis'

@description('Azure region. Defaults to the resource group\'s.')
param location string = resourceGroup().location

@description('Postgres administrator login.')
param postgresAdminUser string = 'pyxisadmin'

@secure()
@description('Postgres administrator password (GitHub secret POSTGRES_ADMIN_PASSWORD).')
param postgresAdminPassword string

@description('Postgres major version offered by Azure flexible server.')
param postgresVersion string = '17'

// Globally unique names (ACR and Postgres hostnames are public DNS names).
var suffix = uniqueString(resourceGroup().id)
var acrName = take('${replace(prefix, '-', '')}acr${suffix}', 50)
var pgName = take('${prefix}-pg-${suffix}', 63)

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: { name: 'Basic' }
  properties: {
    // The apps pull with the registry's admin credentials (no role assignment needed, so a
    // Contributor-only deploy identity is enough). See docs/deploy-azure.md to switch to a managed identity.
    adminUserEnabled: true
  }
}

resource pg 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: pgName
  location: location
  sku: {
    name: 'Standard_B1ms'
    tier: 'Burstable'
  }
  properties: {
    version: postgresVersion
    administratorLogin: postgresAdminUser
    administratorLoginPassword: postgresAdminPassword
    storage: { storageSizeGB: 32 }
    backup: {
      backupRetentionDays: 7
      geoRedundantBackup: 'Disabled'
    }
    highAvailability: { mode: 'Disabled' }
    network: { publicNetworkAccess: 'Enabled' }
  }
}

resource db 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: pg
  name: 'app'
  properties: {
    charset: 'UTF8'
    collation: 'en_US.utf8'
  }
}

// 0.0.0.0-0.0.0.0 is Azure's "allow Azure services" rule: the Container Apps reach the server, the
// internet doesn't (the server also requires TLS). A VNet-integrated setup is the production upgrade.
resource pgAzure 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2024-08-01' = {
  parent: pg
  name: 'AllowAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

output acrName string = acr.name
output acrLoginServer string = acr.properties.loginServer
output environmentName string = env.name
output environmentDomain string = env.properties.defaultDomain
output postgresHost string = pg.properties.fullyQualifiedDomainName
output postgresAdminUser string = postgresAdminUser
