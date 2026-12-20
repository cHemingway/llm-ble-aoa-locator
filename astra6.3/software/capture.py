"""USB bench client for the pinned S3 ESP-SDR implementation. No networking."""
import numpy as np, zlib, time, argparse
def decode(raw,n,crc):
    if len(raw)!=4*n or zlib.crc32(raw)!=crc:raise ValueError('short/corrupt burst')
    w=np.frombuffer(raw,dtype='<u4')
    if np.any(w==0xa5a0055a):raise ValueError('stale sample')
    def sign(x):return ((x.astype(np.int32)+512)%1024)-512
    return sign(w)-1j*sign(w>>10), ((w>>20)&255).astype('u1')

def acquire(device,filename,gain,freq=2440):
    import serial
    with serial.Serial(device,2000000,timeout=1) as s:
        def cmd(x):s.write((x+'\n').encode())
        nonce='SYNC '+str(time.time_ns())
        for attempt in range(6):
            cmd(nonce)
            if s.readline().strip()==nonce.encode():break
        else:raise RuntimeError('no SYNC echo')
        for x in (f'FREQ {freq}',f'GAIN MANUAL {gain}'):
            cmd(x)
            line=s.readline()
            if not line.startswith(b'OK'):raise RuntimeError(line)
        cmd('CAP 16380 6')
        header=s.readline().split()
        if len(header)!=4 or header[0]!=b'DATA' or header[1]!=b'16380':raise RuntimeError(header)
        raw=s.read(4*16380)
        iq,g=decode(raw,16380,int(header[2],16))
        np.savez(filename,iq=iq,gain=g,rf_hz=freq*1e6,fs=16e6,elapsed_us=int(header[3]),raw=np.frombuffer(raw,'<u4'))
        print('Gain codes',np.unique(g),'Elapsed us',header[3])
        if np.ptp(g) or np.any(abs(iq.real)>=511) or np.any(abs(iq.imag)>=511):
            raise ValueError('unstable gain or clipping, file for diagnosis only')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('device');p.add_argument('filename');p.add_argument('gain',type=int);p.add_argument('--freq',type=int,default=2440)
    acquire(**vars(p.parse_args()))
