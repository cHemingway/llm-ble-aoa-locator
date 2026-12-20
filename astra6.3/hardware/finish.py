from pathlib import Path
import re
stack="""(stackup
(layer "F.SilkS" (type "Top Silk Screen"))
(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01) (epsilon_r 3.8))
(layer "F.Cu" (type "copper") (thickness 0.035))
(layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.019))
(layer "In1.Cu" (type "copper") (thickness 0.0152))
(layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.019))
(layer "In2.Cu" (type "copper") (thickness 0.0152))
(layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4) (loss_tangent 0.019))
(layer "B.Cu" (type "copper") (thickness 0.035))
(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01) (epsilon_r 3.8))
(layer "B.SilkS" (type "Bottom Silk Screen"))
(copper_finish "ENIG") (dielectric_constraints yes))"""
for f in [*Path('Orbit.pretty').glob('*.kicad_mod'),Path('Orbit.kicad_pcb')]:
 s=f.read_text()
 s=re.sub(r'\$\{KICAD9_3DMODEL_DIR\}/[^/]+/',r'${KIPRJMOD}/models/',s)
 s=re.sub(r'\(layers "F.Cu" "B.Cu" "In1.Cu" "In2.Cu" "In3.Cu".*?"In30.Cu"\s*\)','(layers "F.Cu" "B.Cu" "In1.Cu" "In2.Cu")',s,flags=re.S)
 if f.suffix=='.kicad_pcb' and '(stackup' not in s:s=s.replace('(setup','(setup\n'+stack,1)
 f.write_text(s)
