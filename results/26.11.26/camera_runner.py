"""Start each predeclared replay when its complete measured evidence is ready."""
from common import *
from run import execute
import time
for mode in MODES[1:]:
 while not (D/'query'/mode/'runtime.json').exists():time.sleep(1)
 print('READY',mode,flush=True);print(execute(sys.argv[1],'three','adaptive_objects_bonus',mode),flush=True)
