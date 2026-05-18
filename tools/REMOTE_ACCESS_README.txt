Goal
====
Enable this workstation to control cfd_desktop through WinRM and access
\\cfd_desktop\C$ with an administrator account.

On cfd_desktop through RDP
==========================
1. Open Z:\ or \\cfd_desktop\SHARED.
2. Right-click run-elevated-enable-cfd-desktop-remote-access.bat and choose
   Run as administrator.
3. Accept the UAC prompt.
4. The script writes:
   Z:\enable_remote_access_log.txt

Equivalent elevated PowerShell command on cfd_desktop:

  powershell -NoProfile -ExecutionPolicy Bypass -File "Z:\enable-cfd-desktop-remote-access.ps1"

On this workstation
===================
Open PowerShell as Administrator in C:\AI_projects\Ansys_CSE and run:

  powershell -NoProfile -ExecutionPolicy Bypass -File ".\tools\enable-local-winrm-client.ps1"

Then test:

  Test-WSMan cfd_desktop
  Test-NetConnection cfd_desktop -Port 5985
  net use \\cfd_desktop\C$ /user:cfd_desktop\YOUR_ADMIN_USER

Security note
=============
C$ is full-drive administrative access. Keep this on a private LAN and use
a strong administrator password. The remote script disables WinRM Basic auth
and disallows unencrypted WinRM traffic.
