# pyinstaller build_server.spec
a = Analysis(['run.py'], pathex=[],
             datas=[('app/templates','app/templates'), ('app/static','app/static')],
             hiddenimports=['waitress', 'openpyxl'],)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name='Start SeedOps', console=True, onefile=True)
