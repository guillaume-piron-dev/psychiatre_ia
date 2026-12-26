#!/usr/bin/env bash
# Paquets Linux x86_64 depuis dist/psychiatre_ia : .deb, .rpm, .AppImage, .tar.gz (dans sortie/)
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(python3 -c 'import consultation; print(consultation.__version__)')
sortie=$PWD/sortie; travail=$PWD/build/linux; app=$PWD/dist/psychiatre_ia
rm -rf "$travail"; mkdir -p "$sortie" "$travail"

entree_bureau() {  # $1 : commande
  cat <<EOF
[Desktop Entry]
Type=Application
Name=Psychiatre IA
Comment=Consultation de modèles de langage locaux
Exec=$1
Icon=psychiatre_ia
Terminal=false
Categories=Development;Utility;
EOF
}

# --- arborescence commune au .deb et au .rpm
racine=$travail/racine
mkdir -p "$racine/opt" "$racine/usr/bin" "$racine/usr/share/applications" \
  "$racine/usr/share/icons/hicolor/256x256/apps" "$racine/usr/share/icons/hicolor/scalable/apps" "$racine/usr/share/doc/psychiatre-ia"
cp -a "$app" "$racine/opt/psychiatre_ia"
ln -s /opt/psychiatre_ia/psychiatre_ia "$racine/usr/bin/psychiatre_ia"
ln -s /opt/psychiatre_ia/psychiatre_ia_cli "$racine/usr/bin/psychiatre_ia_cli"
entree_bureau psychiatre_ia > "$racine/usr/share/applications/psychiatre_ia.desktop"
cp paquets/icones/psychiatre_ia.png "$racine/usr/share/icons/hicolor/256x256/apps/"
cp paquets/icones/psychiatre_ia.svg "$racine/usr/share/icons/hicolor/scalable/apps/"
cp LICENSE "$racine/usr/share/doc/psychiatre-ia/copyright"
chmod -R u+rwX,go+rX,go-w "$racine"

# --- .deb
deb=$travail/deb; cp -a "$racine" "$deb"; mkdir -p "$deb/DEBIAN"
cat > "$deb/DEBIAN/control" <<EOF
Package: psychiatre-ia
Version: $version
Architecture: amd64
Maintainer: Guillaume Piron <193913561+guillaume-piron-dev@users.noreply.github.com>
Installed-Size: $(du -sk "$racine" | cut -f1)
Depends: libc6 (>= 2.35)
Section: devel
Priority: optional
Homepage: https://github.com/guillaume-piron-dev/psychiatre_ia
Description: Consultation de modèles de langage locaux
 Mesure les défauts d'un modèle local (inventions, instabilité, complaisance...),
 propose des réglages et compare avant et après.
EOF
dpkg-deb --root-owner-group --build "$deb" "$sortie/psychiatre-ia_${version}_amd64.deb"

# --- .rpm
cat > "$travail/psychiatre-ia.spec" <<EOF
Name: psychiatre-ia
Version: $version
Release: 1
Summary: Consultation de modèles de langage locaux
License: Apache-2.0
URL: https://github.com/guillaume-piron-dev/psychiatre_ia
AutoReqProv: no
Requires: glibc >= 2.35
%global debug_package %{nil}
%global __os_install_post %{nil}
%define _build_id_links none
%description
Mesure les défauts d'un modèle local, propose des réglages et compare avant et après.
%install
mkdir -p %{buildroot}
cp -a $racine/. %{buildroot}/
%files
%defattr(-,root,root,-)
/opt/psychiatre_ia
/usr/bin/psychiatre_ia
/usr/bin/psychiatre_ia_cli
/usr/share/applications/psychiatre_ia.desktop
/usr/share/icons/hicolor/256x256/apps/psychiatre_ia.png
/usr/share/icons/hicolor/scalable/apps/psychiatre_ia.svg
/usr/share/doc/psychiatre-ia
EOF
rpmbuild -bb --quiet --target x86_64 --define "_topdir $travail/rpm" "$travail/psychiatre-ia.spec"
cp "$travail"/rpm/RPMS/x86_64/*.rpm "$sortie/"

# --- .AppImage (outil et moteur figés par empreinte)
appdir=$travail/PsychiatreIA.AppDir; mkdir -p "$appdir/usr/lib"
cp -a "$app" "$appdir/usr/lib/psychiatre_ia"
entree_bureau psychiatre_ia > "$appdir/psychiatre_ia.desktop"
cp paquets/icones/psychiatre_ia.png "$appdir/psychiatre_ia.png"
cat > "$appdir/AppRun" <<'EOF'
#!/bin/sh
# « --cli » en premier argument : ligne de commande au lieu de l'interface
ici=$(dirname "$(readlink -f "$0")")/usr/lib/psychiatre_ia
if [ "$1" = "--cli" ]; then shift; exec "$ici/psychiatre_ia_cli" "$@"; fi
exec "$ici/psychiatre_ia" "$@"
EOF
chmod +x "$appdir/AppRun"
curl -sSLf -o "$travail/appimagetool" https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
curl -sSLf -o "$travail/moteur" https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64
sha256sum -c - <<EOF
ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0  $travail/appimagetool
2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d  $travail/moteur
EOF
chmod +x "$travail/appimagetool"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$travail/appimagetool" --no-appstream --runtime-file "$travail/moteur" \
  "$appdir" "$sortie/psychiatre_ia-${version}-x86_64.AppImage"

# --- .tar.gz portable
tar -C dist --owner=0 --group=0 -czf "$sortie/psychiatre_ia-${version}-linux-x86_64.tar.gz" psychiatre_ia
ls -l "$sortie"
