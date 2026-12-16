import sys
for m in ("PIL","matplotlib","numpy","scipy"):
    try: __import__(m); print("HAVE",m)
    except Exception as e: print("NO",m,e)
