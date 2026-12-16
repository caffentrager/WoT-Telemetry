"""Build the local telemetry package with Python 2.7."""
from __future__ import print_function
import imp
import marshal
import os
import struct
import sys
import time
import zipfile

if sys.version_info[:2] != (2, 7):
    sys.exit('Run build.py with Python 2.7')
os.chdir(os.path.dirname(os.path.abspath(__file__)))
folder = os.path.abspath('tools/.wot-local/telemetry')
for directory in ('dist', folder):
    if not os.path.isdir(directory):
        os.makedirs(directory)
snapshot = os.path.join(folder, 'latest.json').decode(sys.getfilesystemencoding())
with open('mod_telemetry.py', 'rb') as f:
    source = f.read().replace("'__SNAPSHOT_PATH__'", repr(snapshot))
with open('meta.xml', 'rb') as f:
    meta = f.read().replace('{{VERSION}}', '0.4.0')
code = compile(source, 'mod_telemetry.py', 'exec')
header = imp.get_magic() + struct.pack('<I', int(time.time()))
target = 'dist/local.telemetry_0.4.0.wotmod'
with zipfile.ZipFile(target, 'w', zipfile.ZIP_STORED) as package:
    package.writestr('meta.xml', meta)
    package.writestr('res/scripts/client/gui/mods/mod_telemetry.pyc', header + marshal.dumps(code))
print(target)
