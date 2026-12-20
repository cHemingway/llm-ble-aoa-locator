import cadquery as cq
def body(w,d,h,r=.1):
 return cq.Workplane('XY').box(w,d,h,centered=(True,True,False)).edges('|Z').fillet(r)
def save(obj,name):cq.exporters.export(obj,'models/'+name+'.step')
save(body(1.6,1.6,.6),'Skyworks_SKY13575_639LF')
save(body(18,19.2,.82).union(body(16,15,2.5,.5).translate((0,-1,.82))).union(body(3,3,2.3).translate((6,7.8,.82))),'ESP32-S3-WROOM-1U')
save(body(8.94,7.35,3.3).edges('|Y').fillet(.35).cut(body(8.3,6,2.55).translate((0,-1,.38))).union(body(6,5,.6).translate((0,-.35,1.32))),'USB_C_Receptacle_HRO_TYPE-C-31-M-12')
