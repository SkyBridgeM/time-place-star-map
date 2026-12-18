# Build with pyinstaller StarMap.spec (COLLECT creates an onedir bundle).
from importlib.metadata import distribution
from PyInstaller.utils.hooks import collect_data_files

datas = [("time_place_star_map/studio", "time_place_star_map/studio")]
datas.append(("THIRD_PARTY_NOTICES.md", "."))
for package in ("tzfpy", "fastapi", "uvicorn"):
    dist = distribution(package)
    datas.extend((str(dist.locate_file(f)), f"licenses/{package}")
                 for f in dist.files if f.parent.name == "licenses")
for package in ("skyfield", "tzdata"):
    datas += collect_data_files(package)

a = Analysis(
    ["app.py"], datas=datas,
    hiddenimports=["uvicorn.loops.asyncio", "uvicorn.protocols.http.h11_impl",
                   "uvicorn.lifespan.on", "skia", "tzfpy"],
    excludes=["fontTools", "pandas", "nicegui", "pytest", "tkinter", "IPython",
              "psutil", "httpx", "setuptools", "matplotlib.pyplot",
              "timezonefinder", "timezonefinder_data", "h3"],
    hooksconfig={"matplotlib": {"backends": ["Agg"]}},
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="StarMap", console=True)
bundle = COLLECT(exe, a.binaries, a.datas, name="StarMap")
