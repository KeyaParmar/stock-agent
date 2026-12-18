"""python show_runs.py       -> list runs
python show_runs.py 3     -> every step of run 3"""
import sqlite3, sys
import config

db = sqlite3.connect(config.DB_PATH)
if len(sys.argv) > 1:
    for r in db.execute("SELECT role,tool,args,is_error,content FROM events WHERE run_id=? AND role!='system' ORDER BY id",
                        (sys.argv[1],)):
        print(r)
else:
    for r in db.execute("SELECT id,user,status,prompt FROM runs ORDER BY id"):
        print(r)
