$ErrorActionPreference = "Stop"

$publicName = "Ethernet"
$privateName = "Ethernet 2"

Write-Host "Enabling Internet Connection Sharing:"
Write-Host "  Internet/public: $publicName"
Write-Host "  CFD/private:     $privateName"

$netShare = New-Object -ComObject HNetCfg.HNetShare
$connections = @($netShare.EnumEveryConnection())

function Get-ShareConfigByName {
  param([string]$Name)

  foreach ($conn in $connections) {
    $props = $netShare.NetConnectionProps($conn)
    if ($props.Name -eq $Name) {
      return $netShare.INetSharingConfigurationForINetConnection($conn)
    }
  }

  throw "Network connection '$Name' not found"
}

$public = Get-ShareConfigByName $publicName
$private = Get-ShareConfigByName $privateName

foreach ($cfg in @($public, $private)) {
  if ($cfg.SharingEnabled) {
    $cfg.DisableSharing()
  }
}

# 0 = public/shared internet connection, 1 = private/home connection.
$public.EnableSharing(0)
$private.EnableSharing(1)

Start-Sleep -Seconds 5

Write-Host ""
Write-Host "Local private adapter after ICS:"
Get-NetIPConfiguration -InterfaceAlias $privateName |
  Format-List InterfaceAlias, IPv4Address, IPv4DefaultGateway, DNSServer

Write-Host ""
Write-Host "Done. Renew DHCP on cfd_desktop if it does not pick up 192.168.137.x automatically."
