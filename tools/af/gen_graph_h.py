# -*- coding: utf-8 -*-
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
g = json.load(open(os.path.join(HERE, 'yolo_graph.json')))
wm = json.load(open(os.path.join(HERE, 'yolo_wmeta.json')))
consts = json.load(open(os.path.join(HERE, 'yolo_consts.json')))
T = {'Conv':0,'Sigmoid':1,'Mul':2,'Add':3,'Sub':4,'Div':5,'Concat':6,'MaxPool':7,'Resize':8,'Reshape':9,'Transpose':10,'Split':11,'Slice':12,'Softmax':13}
L = ['#ifndef YOLO_GRAPH_H','#define YOLO_GRAPH_H',
     '#define NVALS %d' % g['nvals'], '#define NOPS %d' % len(g['ops']),
     '#define IN_ID %d' % g['in'], '#define OUT_ID %d' % g['out'],
     'typedef struct { int t,i0,i1,i2,i3,ni,o0,o1,o2,o3,no;',
     '  int s0,s1,p0,p1,p2,p3,g,k0,k1,axis;',
     '  int pm0,pm1,pm2,pm3,sh0,sh1,sh2,sh3,nshape;',
     '  float sc0,sc1,sc2,sc3;',
     '  int st0,st1,st2,st3,en0,en1,en2,en3,ax0,ax1,ax2,ax3,nse;',
     '  int w0,w1,w2,w3,boff,bn; } YOp;',
     'static const YOp OPS[NOPS] = {']
bias = []
for op in g['ops']:
    t = T[op['t']]
    i = op['i'] + [0]*(4-len(op['i'])); o = op['o'] + [0]*(4-len(op['o']))
    s = op.get('s',[1,1]); p = op.get('p',[0,0,0,0]); k = op.get('k',[2,2])
    perm = op.get('perm',[0,1,2,3])[:4]; perm += [0]*(4-len(perm))
    shape = op.get('shape',[]); nshape=len(shape); shape=(shape+[0]*4)[:4]
    scales = op.get('scales',[0,0,0,0])[:4]; scales=(scales+[0]*4)[:4]
    st=(op.get('starts',[])+[0]*4)[:4]; en=(op.get('ends',[])+[0]*4)[:4]; ax=(op.get('axes',[])+[0]*4)[:4]
    nse=len(op.get('starts',[]))
    ws=(op.get('ws',[0,0,0,0])+[0]*4)[:4]
    b=op.get('b',[]); boff=len(bias); bn=len(b); bias+=b
    vals = [t,i[0],i[1],i[2],i[3],len(op['i']),o[0],o[1],o[2],o[3],len(op['o']),
        s[0],s[1],p[0],p[1],p[2],p[3],op.get('g',1),k[0],k[1],op.get('axis',0),
        perm[0],perm[1],perm[2],perm[3],shape[0],shape[1],shape[2],shape[3],nshape]
    vals += ['%.8g'%x for x in scales]
    vals += [st[0],st[1],st[2],st[3],en[0],en[1],en[2],en[3],ax[0],ax[1],ax[2],ax[3],nse,
        ws[0],ws[1],ws[2],ws[3],boff,bn]
    L.append('{' + ','.join(str(x) for x in vals) + '},')
L.append('};')
L.append('#define NBA %d' % len(bias))
L.append('static const float BIAS[NBA] = {%s};' % ','.join('%.6ff'%v for v in bias))
L.append('#define NWM %d' % len(wm))
L.append('typedef struct { int v, off, n, soff, zoff, nch; } YW;')
L.append('static const YW WM[NWM] = {')
scall=[]; zpall=[]
for w in wm:
    sc=w['sc']; zp=w['zp']
    L.append('{%d,%d,%d,%d,%d,%d},' % (w['v'], w['off'], w['n'], len(scall), len(zpall), len(sc)))
    scall+=sc; zpall+=zp
L.append('};')
L.append('#define NSC %d' % len(scall))
L.append('static const float WSC[NSC] = {%s};' % ','.join('%.8ff'%x for x in scall))
L.append('static const float WZP[NSC] = {%s};' % ','.join('%.8ff'%x for x in zpall))
L.append('static const int SHP[NVALS][5] = {')
for v in range(g['nvals']):
    s0 = g['shapes'].get(str(v)) or (consts.get(str(v)) or {}).get('s')
    if s0 is not None and len(s0) == 0: s0 = [1]
    if s0:
        nd = len(s0); s = (s0 + [0,0,0,0])[:4]
        L.append('{%d,%d,%d,%d,%d},' % (nd, s[0], s[1], s[2], s[3]))
    else:
        L.append('{0,0,0,0,0},')
L.append('};')
cdata=[]; cmeta=[]
for v, arr in consts.items():
    cmeta.append((int(v), len(cdata), len(arr['d']))); cdata += arr['d']
L.append('#define NCM %d' % len(cmeta))
L.append('static const int CM[NCM][3] = {')
for v,off,n in cmeta: L.append('{%d,%d,%d},' % (v,off,n))
L.append('};')
L.append('#define NCD %d' % len(cdata))
L.append('static const float CD[NCD] = {%s};' % ','.join('%.6ff'%x for x in cdata))
L.append('#endif')
open(os.path.join(HERE, 'yolo_graph.h'), 'w').write('\n'.join(L))
print('header ops', len(g['ops']), 'bias', len(bias), 'wm', len(wm))
