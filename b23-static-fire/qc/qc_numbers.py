import json, math, re
B='/workspace/b23-static-fire-acoustics/'
A=json.load(open(B+'B23-ACOU-1214_approved.json'))
S=json.load(open(B+'build-out/out/sidecar.json'))
AN=json.load(open(B+'build-out/out/anchors.json'))
E=S['elements']
fails=[]; n=0
def chk(cond,msg):
    global n; n+=1
    if not cond: fails.append(msg)
L,R,T,Bo=420.0,3560.0,300.0,1740.0
def xlog(r): return L+(math.log10(r)-math.log10(400))/(math.log10(20000)-math.log10(400))*(R-L)
def ylin(v,lo,hi): return Bo-(v-lo)/(hi-lo)*(Bo-T)
def ylog(v,lo,hi): return Bo-(math.log10(v)-math.log10(lo))/(math.log10(hi)-math.log10(lo))*(Bo-T)
def close(a,b,tol=0.0015): return abs(a-b)<=tol
# C1 sweeps
for s in 'AB':
    sw=A['far_field_sweep_central'][s]
    for end in ('first','last'):
        e=E[f'c1-sweep-{s}-{end}']
        poly=e.get('polyline') or E[f'c1-sweep-{s}-first']['polyline']
        if end=='first':
            chk(len(poly)==12, f'c1 sweep {s} len {len(poly)}')
            for p,a in zip(poly,sw):
                chk(p['r_m']==a['r_m'] and p['OASPL_dB']==a['OASPL_dB'], f'c1 sweep {s} value {p} vs {a}')
                chk(close(p['x'],xlog(a['r_m'])) and close(p['y'],ylin(a['OASPL_dB'],105,155)), f'c1 sweep {s} px {p}')
        pt=e['point']; exp=sw[0] if end=='first' else sw[-1]
        chk(pt['r_m']==exp['r_m'] and pt['OASPL_dB']==exp['OASPL_dB'], f'c1 sweep {s} {end} point')
        chk(e['scenario']=='central', f'c1 sweep {s} scenario')
# C2 sweeps
for s in 'AB':
    sw=A['far_field_sweep_central'][s]
    e=E[f'c2-sweep-{s}-first']; poly=e['polyline']
    chk(len(poly)==12, f'c2 sweep {s} len')
    for p,a in zip(poly,sw):
        chk(p['r_m']==a['r_m'] and p['peak_Pa']==a['peak_Pa'], f'c2 sweep {s} value {p} vs {a}')
        chk(close(p['x'],xlog(a['r_m'])) and close(p['y'],ylog(a['peak_Pa'],20,4000)), f'c2 sweep {s} px {p}')
    for end,exp in (('first',sw[0]),('last',sw[-1])):
        pt=E[f'c2-sweep-{s}-{end}']['point']
        chk(pt['r_m']==exp['r_m'] and pt['peak_Pa']==exp['peak_Pa'], f'c2 sweep {s} {end}')
# C1/C2/C3 marks
fm=A['far_field_marks']
slots={500:943.3333,1000:1990.0,5000:3036.6667}
for c,key in (('c1','OASPL_dB'),('c2','peak_Pa'),('c3','ground_TNT_kg_doc_cleared')):
  for s in 'AB':
    for sc in ('central','low'):
      for a in fm[s][sc]:
        k=f"{c}-mark-{s}-{sc}-{a['r_m']}"
        e=E.get(k)
        chk(e is not None, f'missing {k}')
        if not e: continue
        chk(e.get(key)==a[key], f'{k} {key}={e.get(key)} approved {a[key]}')
        chk(e['model_edge']==a['model_edge'], f'{k} model_edge')
        chk(e['filled']==(sc=='central'), f'{k} filled')
        chk(e['shape']==('circle' if s=='A' else 'square'), f'{k} shape')
        m=e['mapped_px']
        if c=='c1': ex,ey=xlog(a['r_m']),ylin(a['OASPL_dB'],105,155)
        elif c=='c2': ex,ey=xlog(a['r_m']),ylog(a['peak_Pa'],20,4000)
        else: ex,ey=slots[a['r_m']]+(-40 if s=='A' else 40), ylog(a['ground_TNT_kg_doc_cleared'],1,5000)
        chk(close(m['x'],ex) and close(m['y'],ey), f'{k} mapped {m} expected ({ex:.4f},{ey:.4f})')
        an=e['anchor_px']; chk(AN.get(k)==an, f'{k} anchors.json differs')
        if not e['filled']:
            chk(close(an['x'],m['x']) and close(an['y'],m['y']-9), f'{k} hollow anchor')
        else:
            chk(an==m, f'{k} filled anchor')
        if a['model_edge'] and c!='c3': chk('model edge' in e['labels'], f'{k} model edge label')
# BYU
for b in A['byu_reference_measured_starship_launch']['points']:
    k=f"c1-mark-BYU-{b['r_m']}"; e=E[k]
    chk(e['OASPL_dB']==b['OASPL_dB'] and e['shape']=='diamond', k)
    chk(close(e['mapped_px']['x'],xlog(b['r_m'])) and close(e['mapped_px']['y'],ylin(b['OASPL_dB'],105,155)), k+' px')
# C4
nf=A['near_field_band_rms']
def x4(v): return L+(v-140)/(175-140)*(R-L)
for c in ('tl','tr','br','bl'):
    chk(E['c4-band-'+c]['overall_dB']==nf['overall_dB'], 'c4 band '+c)
rows={'80':540,'100':1020,'160':1500}
for br in nf['by_range']:
  for s in 'AB':
    pair=br[f'case{s}_dB']
    for end,v in (('lo',pair[0]),('hi',pair[1])):
      k=f"c4-bar-{br['r_m']}-{s}-{end}"; e=E[k]
      chk(e['dB']==v and e['case_dB']==pair, f'{k} {e["dB"]} vs {v}')
      chk(close(e['anchor_px']['x'],x4(v)), f'{k} x {e["anchor_px"]} vs {x4(v):.4f}')
chk(close(E['c4-band-tl']['anchor_px']['x'],x4(148)) and close(E['c4-band-tr']['anchor_px']['x'],x4(168)), 'c4 band corners x')
# C5
rb=A['refraction_bounds_by_bearing']
cx,cy,rmax=1990.0,1020.0,660.0
def pol(az,d):
    r=(d+6)/10*rmax; a=math.radians(az); return cx+r*math.sin(a), cy-r*math.cos(a)
for t in rb['table']:
  for which,key in (('dlow','delta_dB_low'),('dhigh','delta_dB_high')):
    az=t['az_deg']; v=t[key]
    if v==0:
      e=E.get(f'c5-{which}-{az}'); chk(e is not None and e['delta_dB']==0 and e['drawn'] is False, f'c5 {which} {az} zero')
    else:
      z=E.get(f'c5-{which}-{az}-at-zero'); w=E.get(f'c5-{which}-{az}-at-value')
      chk(z is not None and w is not None, f'c5 {which} {az} missing')
      if z and w:
        chk(w['delta_dB']==v and z['delta_dB']==v, f'c5 {which} {az} value {w["delta_dB"]} vs {v}')
        ex=pol(az,v); chk(close(w['anchor_px']['x'],ex[0],0.01) and close(w['anchor_px']['y'],ex[1],0.01), f'c5 {which} {az} px {w["anchor_px"]} vs {ex}')
        ez=pol(az,0); chk(close(z['anchor_px']['x'],ez[0],0.01) and close(z['anchor_px']['y'],ez[1],0.01), f'c5 {which} {az} zero px')
cb=rb['camera_bearing_deg']
chk(E['c5-camera-bearing']['bearing_deg']==cb['value'] and E['c5-camera-bearing']['bearing_range_deg']==cb['range'],'c5 camera')
# element count accounting
print('elements', len(E), 'anchors', len(AN))
print('checks', n, 'fails', len(fails))
for f in fails: print('FAIL', f)
# list element ids
from collections import Counter
print(Counter(k.split('-')[0]+'-'+E[k]['family'] for k in E))
print('anchor keys not in elements:', [k for k in AN if k not in E])
print('elements without anchor:', [k for k,e in E.items() if 'anchor_px' not in e])
