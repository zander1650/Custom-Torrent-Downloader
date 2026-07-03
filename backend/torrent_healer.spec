# PyInstaller spec: bundles the Python backend + built React UI into one exe.
# Build:  npm run build  then  .venv\Scripts\pyinstaller backend\torrent_healer.spec
from pathlib import Path

project_root = Path(SPECPATH).parent

a = Analysis(
    [str(project_root / "backend" / "launcher.py")],
    pathex=[str(project_root)],
    datas=[(str(project_root / "dist"), "dist")],
    hiddenimports=[
        "libtorrent",
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name="TorrentHealer",
    console=False,
    upx=False,
)
