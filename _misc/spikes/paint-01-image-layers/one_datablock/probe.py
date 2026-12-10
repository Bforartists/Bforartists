import sys
try:
    import OpenImageIO as oiio; print("OIIO", oiio.__version__)
except Exception as e: print("no OIIO", e)
try:
    import OpenEXR; print("OpenEXR py")
except Exception as e: print("no OpenEXR", e)
import numpy; print("numpy", numpy.__version__)
import bpy; print(sys.version)
