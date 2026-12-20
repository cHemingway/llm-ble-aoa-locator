from capture import decode
import numpy as np,zlib
x=np.arange(-512,512,dtype=np.int32)
raw=((x&1023)|((x[::-1]&1023)<<10)|(43<<20)).astype('<u4').tobytes()
iq,g=decode(raw,1024,zlib.crc32(raw))
assert np.all(g==43) and np.array_equal(iq,x-1j*x[::-1])
try:decode(raw[:-1],1024,zlib.crc32(raw))
except ValueError:pass
else:raise AssertionError()
print('PASS signed 10-bit, Q polarity, gain field and truncation')
