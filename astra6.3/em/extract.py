"""Run under the simulator interpreter with h5py after final."""
import h5py,numpy as np
for i in range(1,9):
 d='runs/ring%d/'%i
 with h5py.File(d+'Ht.h5') as h:
    np.savez(d+'Ht.npz',H=h['FieldData/FD/f0_real'][:]+1j*h['FieldData/FD/f0_imag'][:],x=h['Mesh/x'][:],y=h['Mesh/y'][:])
