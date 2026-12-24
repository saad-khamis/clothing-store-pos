# PyInstaller build of the Windows app:  pyinstaller installer/4m-store.spec
import os

from PyInstaller.utils.hooks import collect_data_files

root = os.path.dirname(SPECPATH)
a = Analysis(
    [os.path.join(root, "main.py")],
    pathex=[root],
    datas=[(os.path.join(root, "assets"), "assets"), (os.path.join(root, "fonts"), "fonts"),
           *collect_data_files("customtkinter")],
    hiddenimports=["uharfbuzz", "self_test", "PIL._tkinter_finder"],
    excludes=["pytest", "numpy", "matplotlib"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="4M Store", console=False,
          icon=os.path.join(root, "assets", "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="4M Store")
