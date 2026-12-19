# WindowsiOS VM file builder

This private repository builds the three runtime files used by
[WindowsiOS](https://github.com/calebvigilante54-boop/WindowsiOS):

- `windows11.hvsparse` — the Windows 11 ARM64 virtual disk
- `code.fd` — EDK2 UEFI firmware
- `vars.fd` — initialized UEFI NVRAM with Windows Boot Manager

The workflow checks out the public WindowsiOS source, provisions the Windows
disk from a licensed Microsoft Windows 11 24H2 ARM64 ESD, and uploads the
results as short-lived private Actions artifacts. It also creates a UEFI-bootable
ARM64 installer ISO. The ISO boots the custom WinPE installer and automatically
applies Windows 11 Pro; it is separate from the preinstalled WindowsiOS VM disk.
The workflow keeps Windows Defender, Windows Update, and SmartScreen enabled; it
does not run the optional security-reducing lite optimizer. Generated files and
Windows installation media are not committed to this repository.

## Set up the ESD secret

In **Settings → Secrets and variables → Actions**, add:

- `WINDOWS_ESD_URL` — a direct download URL for your licensed ARM64 ESD.
- `WINDOWS_ESD_SHA256` — optional for HTTPS; required for HTTP, using a checksum
  from a trusted source.

The URL must remain valid while the workflow downloads the ESD. HTTP is
unencrypted, so the downloader rejects HTTP files unless their SHA-256 matches
the trusted checksum you provide. Google Drive links are supported; the
downloader follows Drive's large-file confirmation page and verifies that the
response is a WIM/ESD image. The workflow does not retrieve Windows
installation media from third-party mirrors.

## Build the files

Open **Actions → Build Windows VM files → Run workflow**. The build runs on an
Apple Silicon macOS runner and may take several hours. Download the
`WindowsiOS-VM-files` artifact and place all three files in
`Documents/Machines/Win11` in the WindowsiOS app's container. The separate
`Windows11-ARM64-Installer` artifact contains `windows11_arm64_installer.iso`.

Both artifacts expire after three days. Keep them private: they contain Windows
installation media.
