a = Analysis(['agent/seed_agent.py'], pathex=[], datas=[], hiddenimports=['selenium'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
          name='Start Agent', console=True, onefile=True)
