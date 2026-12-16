# Build on Windows with: pyinstaller --clean --noconfirm packaging/windows.spec
from pathlib import Path
from importlib.metadata import distributions
import hashlib
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

root = Path(SPECPATH).parent
datas = [(str(root / "streamlit_app.py"), "."),
         (str(root / ".streamlit/config.toml"), ".streamlit"),
         (str(root / "data/synthetic/incidents.jsonl"), "data/synthetic"),
         (str(root / "LICENSE"), ".")]
binaries = []
hiddenimports = ["app.components.views", "uvicorn.logging", "uvicorn.loops.auto",
                 "uvicorn.protocols.http.auto", "uvicorn.protocols.websockets.auto", "uvicorn.lifespan.on"]
for package in ["streamlit", "altair", "pydeck"]:
    package_data, package_binaries, package_hidden = collect_all(package)
    datas += package_data
    binaries += package_binaries
    hiddenimports += package_hidden
for package in ["app", "backend", "core", "database", "rag", "ingestion"]:
    hiddenimports += collect_submodules(package)
for distribution in distributions():
    name = distribution.metadata.get("Name")
    if not name:
        continue
    datas += copy_metadata(name)
    for file in distribution.files or []:
        if Path(file).name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
            source = Path(distribution.locate_file(file))
            if source.is_file():
                suffix = hashlib.sha256(str(file).encode()).hexdigest()[:8]
                datas.append((str(source), "third_party_licenses/" + name + "/" + suffix))
python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.is_file():
    datas.append((str(python_license), "third_party_licenses/Python"))

a = Analysis([str(root / "desktop/launcher.py")], pathex=[str(root)], binaries=binaries,
             datas=datas, hiddenimports=hiddenimports,
             excludes=["torch", "transformers", "sentence_transformers", "astrapy", "playwright", "pytest", "matplotlib", "IPython"],
             noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="Factory-Intelligence-AI",
          debug=False, strip=False, upx=False, console=True, disable_windowed_traceback=False)
