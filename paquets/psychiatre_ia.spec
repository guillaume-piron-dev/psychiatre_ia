# PyInstaller : un dossier dist/psychiatre_ia avec deux exécutables (interface sans console, ligne de commande).
import sys
from pathlib import Path

RACINE = Path(SPECPATH).parent
sys.path.insert(0, str(RACINE))
from consultation import __version__

ICONE = {"win32": "psychiatre_ia.ico", "darwin": "psychiatre_ia.icns"}.get(sys.platform)
icone = str(RACINE / "paquets" / "icones" / ICONE) if ICONE else None


def programme(script, nom, console):
    a = Analysis([str(RACINE / "paquets" / script)], pathex=[str(RACINE)],
                 datas=[(str(RACINE / "consultation" / "ui"), "consultation/ui"), (str(RACINE / "LICENSE"), ".")],
                 excludes=["tkinter", "unittest", "pydoc", "consultation.tests"])
    exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name=nom, console=console, icon=icone, upx=False)
    return exe, a


app, a1 = programme("lanceur.py", "psychiatre_ia", False)
cli, a2 = programme("lanceur_cli.py", "psychiatre_ia_cli", True)
dossier = COLLECT(app, cli, a1.binaries, a1.datas, a2.binaries, a2.datas, name="psychiatre_ia", upx=False)

if sys.platform == "darwin":
    # LSUIElement : l'interface est dans le navigateur, une icône de Dock sans fenêtre semblerait bloquée.
    BUNDLE(dossier, name="Psychiatre IA.app", icon=icone, bundle_identifier="fr.untelec.psychiatre-ia",
           version=__version__, info_plist={"LSUIElement": True, "CFBundleDisplayName": "Psychiatre IA",
                                            "NSHumanReadableCopyright": "© 2025-2026 Guillaume Piron, Apache-2.0"})
