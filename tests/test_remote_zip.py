"""A real ZIP extraction validates seeks, block boundaries and bounded request overhead."""
import io,random,unittest,zipfile
from llm_object_classifier.lilocbench_data import RemoteZip
class RemoteZipTest(unittest.TestCase):
 def test_extract_small_chunks_without_one_network_request_per_read(self):
  payload=random.Random(42).randbytes(1_200_000);stream=io.BytesIO()
  with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_STORED) as z:
   z.writestr('ranges.txt',payload);z.writestr('calibration.yaml',b'camera: front\n')
  data=stream.getvalue()
  class Downloads:
   def __init__(self):self.calls=0
   def get(self,url,start,count):self.calls+=1;return data[start:start+count]
  downloads=Downloads()
  with zipfile.ZipFile(RemoteZip(downloads,'https://example.invalid/archive.zip',len(data))) as z:
   with z.open('ranges.txt') as f:
    parts=[]
    while part:=f.read(4096):parts.append(part)
   self.assertEqual(b''.join(parts),payload);self.assertEqual(z.read('calibration.yaml'),b'camera: front\n')
  self.assertLess(downloads.calls,20)
if __name__=='__main__':unittest.main()
