# GLORB Desktop Installer

A standalone desktop application for flashing firmware to GLORB devices (ESP32-S3). Unlike the web installer, this app can recover devices stuck in a boot loop by erasing the flash before reinstalling firmware.

## Prerequisites

- Python 3.9+
- pip

## Setup

```bash
cd desktop-installer
python -m venv venv
source venv/bin/activate   # macOS/Linux
# venv\Scripts\activate    # Windows
pip install -r requirements.txt
```

## Run in development

```bash
python glorb_installer.py
```

## Build standalone executable

```bash
python build.py
```

Output goes to `dist/`. On macOS this produces a bundled app, on Windows a `.exe`.

### macOS: sign, notarize and package

Without notarization macOS refuses to launch a downloaded build, showing
"Apple could not verify 'GLORB Installer' is free of malware". Note that
right-click > Open does **not** bypass this on macOS 15 and later — the only
user-side workaround is System Settings > Privacy & Security > Open Anyway.

One-time setup — generate an App Store Connect API key with Developer access
(App Store Connect > Users and Access > Integrations > App Store Connect API).
Save the downloaded `AuthKey_<KEYID>.p8` to `~/.appstoreconnect/private_keys/`
(`chmod 600`; Apple only lets you download it once), then store the credentials
under the profile name the build script expects:

```bash
xcrun notarytool store-credentials glorb-notary \
  --key ~/.appstoreconnect/private_keys/AuthKey_<KEYID>.p8 \
  --key-id <KEYID> --issuer <ISSUER-UUID>
```

The Issuer ID is shown above the keys table on that same page. Omit `--issuer`
if it is an Individual rather than a Team key.

An app-specific password (`--apple-id` + `--team-id`) also works in principle,
but the API key is scoped to App Store Connect rather than the whole Apple
account and survives password rotation.

Then, after `python build.py`:

```bash
python sign_and_notarize.py
```

This signs every nested binary with the Developer ID certificate under the
hardened runtime (see `entitlements.plist`), notarizes and staples the app,
packages `dist/GLORB-Installer-macOS.dmg`, then notarizes and staples the DMG.
The result launches with no Gatekeeper prompt.

The DMG filename matters: `index.htm` links to the GitHub release asset
`GLORB-Installer-macOS.dmg`, so keep that name when uploading:

```bash
gh release upload v1.0.0-desktop \
  "dist/GLORB-Installer-macOS.dmg" --clobber
```

### Code signing (Windows)

Without signing, SmartScreen shows a warning. Users click "More info" > "Run anyway". For production, sign with an EV code signing certificate.

## Adding a new firmware version

When a new firmware release is added to the web installer:

1. Add the firmware binaries to `bin/` as usual
2. Update the `<select>` dropdown in `index.htm`
3. Add a matching entry to `FIRMWARE_OPTIONS` in `glorb_installer.py`
4. Rebuild and re-upload the desktop app (see above) — the firmware list is
   compiled into the bundle, so source-only changes never reach users

## Icons

Place app icons in `assets/`:
- `icon.icns` — macOS (can convert from PNG using `iconutil` or `sips`)
- `icon.ico` — Windows (can convert from PNG using ImageMagick or an online tool)
