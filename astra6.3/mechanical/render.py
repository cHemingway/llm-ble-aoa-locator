import bpy as b,math,os
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES';s.cycles.samples=14;s.cycles.use_denoising=False
s.render.resolution_x=1050;s.render.resolution_y=920;s.render.resolution_percentage=100
s.world=b.data.worlds.new('Studio');s.world.color=(.22,.24,.28)
def mat(name,col):
 m=b.data.materials.new(name);m.diffuse_color=(*col,1);return m
def stl(name,col):
 b.ops.wm.stl_import(filepath=os.path.abspath(name+'.stl'))
 o=b.context.object;o.data.materials.append(mat(name,col));return o
shell=stl('shell',(.96,.95,.90));mount=stl('plate',(.69,.73,.74));pcb=stl('electronics',(.035,.19,.135))
def point(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
for i,(x,y,z,p) in enumerate([(-90,-120,-155,415000),(120,150,-60,275000),(-120,50,165,420000),(20,-140,120,200000)]):
 b.ops.object.light_add(type='AREA',location=(x,y,z))
 o=b.context.object;o.data.energy=p;o.data.shape='DISK';o.data.size=108;point(o,(0,0,15))
b.ops.object.camera_add(location=(-135,-95,-120));s.camera=c=b.context.object;c.data.type='ORTHO';c.data.clip_end=1500
s.render.image_settings.file_format='PNG'
for title,loc,zoom,sep in [('room',(-145,-85,-139),256,0),('exploded',(-152,-96,154),298,44),('connector',(-52,180,-45),226,0)]:
 pcb.location.z=sep;mount.location.z=2*sep
 c.location=loc;point(c,(0,0,9+sep));c.data.ortho_scale=zoom
 s.render.filepath=os.path.abspath(title+'.png')
 b.ops.render.render(write_still=True)
