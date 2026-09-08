"""Sign, notarize and staple the GLORB Desktop Installer for distribution.

Run this after `python build.py`. Requires a Developer ID Application
certificate in the keychain and a notarytool credential profile:

    xcrun notarytool store-credentials glorb-notary \
      --key ~/.appstoreconnect/private_keys/AuthKey_<KEYID>.p8 \
      --key-id <KEYID> --issuer <ISSUER-UUID>

See README.md for how to obtain the key.

Usage:
    python sign_and_notarize.py [--profile glorb-notary]
"""

import argparse
import os
import shutil
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "GLORB Installer"
IDENTITY = "Developer ID Application: SNRGY Studios AB (Y8N8Q33662)"
ENTITLEMENTS = os.path.join(SCRIPT_DIR, "entitlements.plist")
DIST_DIR = os.path.join(SCRIPT_DIR, "dist")
APP_PATH = os.path.join(DIST_DIR, f"{APP_NAME}.app")
DMG_PATH = os.path.join(DIST_DIR, "GLORB-Installer-macOS.dmg")


def run(cmd, **kw):
    print(f"  $ {' '.join(cmd)}")
    return subprocess.run(cmd, check=True, **kw)


def is_macho(path):
    """True if path is a Mach-O binary that needs its own signature."""
    if os.path.islink(path) or not os.path.isfile(path):
        return False
    try:
        with open(path, "rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    return magic in (
        b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe",   # 64/32-bit little-endian
        b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce",   # big-endian
        b"\xca\xfe\xba\xbe",                         # universal
    )


def sign_app():
    """Sign every nested binary deepest-first, then the bundle itself."""
    print(f"Signing {APP_PATH}")
    targets = []
    for root, _dirs, files in os.walk(APP_PATH):
        for name in files:
            path = os.path.join(root, name)
            if is_macho(path):
                targets.append(path)

    # Deepest paths first so containers are signed after their contents.
    targets.sort(key=lambda p: p.count(os.sep), reverse=True)
    print(f"  {len(targets)} nested binaries")

    base = [
        "codesign", "--force", "--timestamp",
        "--options", "runtime",
        "--entitlements", ENTITLEMENTS,
        "--sign", IDENTITY,
    ]
    for path in targets:
        subprocess.run(base + [path], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # The bundle last, so its seal covers everything above.
    run(base + [APP_PATH])
    run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", APP_PATH])


def notarize(path, profile):
    print(f"Notarizing {os.path.basename(path)} (this can take a few minutes)")
    run(["xcrun", "notarytool", "submit", path,
         "--keychain-profile", profile, "--wait"])


def make_dmg():
    """Package the signed app into a DMG with a single .app at the root."""
    staging = os.path.join(DIST_DIR, "dmg-staging")
    if os.path.isdir(staging):
        shutil.rmtree(staging)
    os.makedirs(staging)
    run(["cp", "-R", APP_PATH, staging])
    run(["hdiutil", "create", "-volname", APP_NAME, "-srcfolder", staging,
         "-ov", "-format", "UDZO", DMG_PATH])
    shutil.rmtree(staging)
    run(["codesign", "--force", "--timestamp", "--sign", IDENTITY, DMG_PATH])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="glorb-notary",
                        help="notarytool keychain profile name")
    args = parser.parse_args()

    if not os.path.isdir(APP_PATH):
        sys.exit(f"No app bundle at {APP_PATH} - run `python build.py` first.")

    sign_app()

    # Notarize and staple the app itself, so a bare .app copied out of the
    # DMG still carries its own ticket.
    zip_path = os.path.join(DIST_DIR, f"{APP_NAME}.zip")
    run(["ditto", "-c", "-k", "--keepParent", APP_PATH, zip_path])
    notarize(zip_path, args.profile)
    os.remove(zip_path)
    run(["xcrun", "stapler", "staple", APP_PATH])

    # Then package, notarize and staple the DMG that users download.
    make_dmg()
    notarize(DMG_PATH, args.profile)
    run(["xcrun", "stapler", "staple", DMG_PATH])

    run(["spctl", "--assess", "--type", "install", "--verbose=2", DMG_PATH])
    print(f"\nDone. Distributable DMG: {DMG_PATH}")


if __name__ == "__main__":
    main()
