#!/usr/bin/env bash
# Image disque macOS depuis « dist/Psychiatre IA.app » (dans sortie/), pour l'architecture de la machine
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(python3 -c 'import consultation; print(consultation.__version__)')
arch=$(uname -m)
rm -rf build/dmg; mkdir -p build/dmg sortie
cp -R "dist/Psychiatre IA.app" build/dmg/
ln -s /Applications build/dmg/Applications
cp LICENSE build/dmg/LICENSE.txt
codesign --verify --deep --strict "build/dmg/Psychiatre IA.app"
hdiutil create -quiet -volname "Psychiatre IA" -srcfolder build/dmg -ov -format UDZO "sortie/psychiatre_ia-${version}-macos-${arch}.dmg"
ls -l sortie
