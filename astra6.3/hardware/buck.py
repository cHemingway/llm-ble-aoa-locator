# TI SLVSDG1C Fig.20. This file is executed in the board generator's namespace.
part('U3','TLV62569DBVR','Package_TO_SOT_SMD/SOT-23-5',90,54,180,[u,g,'LX',u,'FB'],z=1.45)
part('L1','CKCS3015-2.2uH/M','Inductor_SMD/L_Cenker_CKCS3012',90,50.2,0,['LX',v],z=1.5)
cap(12,'10u 10V',86.9,54,u,g,-90,'08')
cap(13,'22u 25V',93.1,54,v,g,-90,'08')
cap(14,'22u 25V',95.2,54,v,g,-90,'08')
r(9,'180k 1%',89.45,58.15,v,'FB',180)
r(10,'40.2k 1%',89.45,56.75,'FB',g)
# Minimise switch copper and use the space between inductor and SOT.
track('LX',.63,(91.1375,53.05),(90.85,53.05),(89.6,51.8),(88.95,51.8),(88.95,50.2))
track(v,1.18,(91.05,50.2),(91.05,50.75),(93.1,52.8),(93.1,53.05),(95.2,53.05))
track(u,.63,(86.9,53.05),(88.8625,53.05))
track('FB',.2,(88.8625,54.95),(88.8625,56.6725),(88.94,56.75),(88.94,58.15))
# Pull EN up with a branch, never use the enable pad to carry input current.
via(u,85.65,53.05);via(u,91.14,55.91)
track(u,.24,(91.1375,54.95),(91.14,55.91))
track(u,.2,(85.65,53.05),(86.45,53.05),(89.31,55.91),(91.14,55.91),l=I)
# Sense VOUT at first capacitor. In1 screens both In2 traces.
via(v,94.15,52.1);via(v,90.74,58.15)
track(v,.2,(93.1,53.05),(94.05,52.1),(94.15,52.1))
track(v,.2,(94.15,52.1),(94.15,56.24),(92.24,58.15),(90.74,58.15),l=I)
track(v,.2,(90.74,58.15),(89.96,58.15))
# Shared top return and stitching, direct thermal connections
z=k.ZONE(B);z.SetLayer(F);z.SetNet(net(g));z.SetLocalClearance(mm(.21));z.SetMinThickness(mm(.16));z.SetPadConnection(k.ZONE_CONNECTION_FULL)
for a,b in [(85.45,53.64),(96.4,53.64),(96.4,57.5),(89.45,57.5),(89.45,54.39),(88.17,54.39),(88.17,56.7),(85.45,56.7)]:z.AppendCorner(pt(a,b),-1)
B.Add(z)
for a,b in [(89.4,54),(90.06,54),(92.42,54),(86.45,55.9),(87.35,55.9),(93.1,55.92),(95.2,55.92)]:via(g,a,b,.5)
# Prohibit automatic tracks under converter. Leave entry and exit outside guard.
for layer in [0,1]:ob(None,layer,90.54,54,10.46,9.6)
track(u,.85,(85.65,53.05),(86.9,53.05))
track(v,.85,(95.2,53.05),(97.1,53.05))
# Expose only the power connections at capacitor banks to system routing.
for n,xy in [(u,(85.65,53.05)),(v,(97.1,53.05))]:
 pads[n]=[p for p in pads[n] if p[0] not in ('U3','R9','C12','C13','C14','L1')]+[('bank','1',*xy)]
# Paired supply vias across the AE2 top layer feed. Stay in the inter-row gap.
track(u,.45,(52.55,6.745),(52.55,5.96),(53.29,5.22),(56.71,5.22),(57.45,5.96),(57.45,6.745))
track(u,.5,(57.45,6.745),(57.45,7.54),(57.87,7.96),(58.78,7.96),(59.15,8.33),(59.15,10.3),(57,12.45),(57,14.5))
track(u,.72,(57,14.5),(57,39.7),(59.9,42.6),(76.7,42.6))
for x in (75.95,76.7,85.35,86.1):via(u,x,42.6,.6,.3)
track(u,.9,(75.95,42.6),(86.1,42.6),l=I)
track(u,.75,(85.35,42.6),(86.1,42.6),(86.1,47),(84.45,48.65),(84.45,51.85),(85.65,53.05))
track(u,.32,(86.1,42.6),(90.15,42.6),(92,44.45),(92,46))
pads[u]=[p for p in pads[u] if p[0]=='D1']+[('tap','1',52.55,6.745)]
# Distribute 3V3 from output bank below the converter, away from the inductor.
track(v,.78,(97.1,53.05),(97.1,57.55),(94.85,59.8),(85.75,59.8),(84,61.55),(84,63))
pads[v]=[p for p in pads[v] if p[0]!='bank']
text("J2   RF / VNA",77.8,91.8,.92)
for idx,(px,py) in enumerate([(56.7,81.9),(63.4,81.9),(92.5,81.9),(56.7,94.2),(99.35,81.9),(63.4,94.2),(92.5,94.2),(99.35,94.2)],1):
 text('C'+str(idx+5 if idx<5 else idx+17),px,py,.8)
