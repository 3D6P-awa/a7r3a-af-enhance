# -*- coding: utf-8 -*-
"""Extract yolov8n@320 onnx -> C graph. Fold Q/DQ to fp32, self-quantize weights int8, infer shapes."""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'pylibs'))
import onnx
from onnx import numpy_helper, helper, shape_inference

m = onnx.load(os.path.join(HERE, 'samples', 'exp_yolov8n_int8.onnx'))
g = m.graph
init = {t.name: numpy_helper.to_array(t) for t in g.initializer}
rewire = {}; extra_init = {}
for n in g.node:
    if n.op_type == 'QuantizeLinear':
        rewire[n.output[0]] = n.input[0]
    elif n.op_type == 'DequantizeLinear':
        q = init.get(n.input[0])
        if q is not None and q.dtype in (np.int8, np.uint8, np.int32):
            sc = init[n.input[1]]; zp = init[n.input[2]] if len(n.input) > 2 else 0
            if np.ndim(sc) == 1: sc = sc.reshape((q.shape[0],) + (1,)*(q.ndim-1))
            if np.ndim(zp) == 1: zp = zp.reshape((q.shape[0],) + (1,)*(q.ndim-1))
            fp = ((q.astype(np.float32) - zp) * sc).astype(np.float32)
            nn = n.input[0] + '_fp32'; extra_init[nn] = fp
            rewire[n.output[0]] = nn
        else:
            rewire[n.output[0]] = n.input[0]
init.update(extra_init)
def resolve(v):
    seen=set()
    while v in rewire and v not in seen: seen.add(v); v=rewire[v]
    return v
nodes = [helper.make_node(n.op_type, [resolve(i) if i else '' for i in n.input], list(n.output),
         name=n.name, **{a.name: helper.get_attribute_value(a) for a in n.attribute})
         for n in g.node if n.op_type not in ('QuantizeLinear','DequantizeLinear')]

# cleaned graph for shape inference
extra_t = [numpy_helper.from_array(v, k) for k, v in extra_init.items()]
cg = helper.make_graph([n for n in nodes], 'clean',
    [i for i in g.input], [o for o in g.output],
    [t for t in g.initializer] + extra_t)
cm = helper.make_model(cg, opset_imports=m.opset_import)
cm = shape_inference.infer_shapes(cm)
shapes = {}
for vi in list(cm.graph.input)+list(cm.graph.output)+list(cm.graph.value_info):
    shapes[vi.name] = [d.dim_value for d in vi.type.tensor_type.shape.dim]

vals = {}
def vid(v):
    v = resolve(v)
    if v not in vals: vals[v] = len(vals)
    return vals[v]

ops=[]; weights={}
for n in nodes:
    ins=[vid(i) for i in n.input if i]; outs=[vid(o) for o in n.output if o]
    a={x.name: helper.get_attribute_value(x) for x in n.attribute}
    op={'t':n.op_type,'i':ins,'o':outs}
    if n.op_type=='Conv':
        wn=resolve(n.input[1]); w=init[wn].astype(np.float32)
        base=wn[:-5] if wn.endswith('_fp32') else wn
        dq=next((x for x in g.node if x.op_type=='DequantizeLinear' and x.input[0]==base), None)
        if dq is not None and init.get(base) is not None and init[base].dtype in (np.int8,np.uint8):
            q=init[dq.input[0]].astype(np.int8)
            sc=init[dq.input[1]].astype(np.float32); zp=init[dq.input[2]].astype(np.float32) if len(dq.input)>2 else np.zeros_like(sc)
            if sc.ndim==0: sc=np.full(q.shape[0],float(sc)); zp=np.full(q.shape[0],float(zp))
            weights[ins[1]]=(q, sc.tolist(), zp.tolist())
        else:
            mx=np.abs(w).max(); s=mx/127.0 if mx>0 else 1.0
            q=np.clip(np.round(w/s),-127,127).astype(np.int8)
            weights[ins[1]]=(q, [float(s)]*q.shape[0], [0.0]*q.shape[0])
        op['ws']=list(w.shape)
        op['s']=list(a.get('strides',[1,1])); op['p']=list(a.get('pads',[0,0,0,0])); op['g']=a.get('group',1)
        if len(n.input)>2 and n.input[2]:
            b=init.get(resolve(n.input[2]))
            if b is not None: op['b']=b.astype(np.float32).tolist()
    elif n.op_type=='MaxPool':
        op['k']=list(a.get('kernel_shape',[2,2])); op['s']=list(a.get('strides',[2,2])); op['p']=list(a.get('pads',[0,0,0,0]))
    elif n.op_type=='Resize':
        op['mode']='nearest'
        if len(n.input)>2 and n.input[2] and resolve(n.input[2]) in init: op['scales']=init[resolve(n.input[2])].tolist()
    elif n.op_type=='Reshape': op['shape']=init[resolve(n.input[1])].tolist()
    elif n.op_type=='Transpose': op['perm']=list(a.get('perm',[]))
    elif n.op_type=='Split':
        op['axis']=a.get('axis',0)
        if len(n.input)>1 and resolve(n.input[1]) in init: op['split']=init[resolve(n.input[1])].tolist()
    elif n.op_type=='Slice':
        st=init.get(resolve(n.input[1])); en=init.get(resolve(n.input[2]))
        op['starts']=st.tolist() if st is not None else []; op['ends']=en.tolist() if en is not None else []
        if len(n.input)>3 and resolve(n.input[3]) in init: op['axes']=init[resolve(n.input[3])].tolist()
    elif n.op_type=='Softmax': op['axis']=a.get('axis',-1)
    elif n.op_type=='Concat': op['axis']=a.get('axis',1)
    ops.append(op)

in_id=vid(g.input[0].name); out_id=vid(g.output[0].name)
# get exact intermediate shapes by running cleaned graph with all outputs
import onnxruntime as ort
allout=[o for n in nodes for o in n.output if o]
cg2=helper.make_graph(nodes,'clean2',list(g.input),
    [helper.make_tensor_value_info(o, onnx.TensorProto.FLOAT, None) for o in allout],
    list(g.initializer)+extra_t)
cm2=helper.make_model(cg2,opset_imports=m.opset_import)
sess=ort.InferenceSession(cm2.SerializeToString(),providers=['CPUExecutionProvider'])
dummy=np.zeros([1,3,320,320],np.float32)
res=sess.run(None,{g.input[0].name:dummy})
runshapes={o:list(r.shape) for o,r in zip(allout,res)}
shapes.update(runshapes)
allshapes={str(vid(k)):v for k,v in shapes.items() if resolve(k) in vals}
# ensure every val has shape (fallback unknown -> compute in C)
json.dump({'in':in_id,'out':out_id,'nvals':len(vals),'ops':ops,'shapes':allshapes},
          open(os.path.join(HERE,'yolo_graph.json'),'w'))
wb=bytearray(); wmeta=[]
for v,(q,sc,zp) in weights.items():
    off=len(wb); wb+=q.tobytes(); wmeta.append({'v':v,'off':off,'n':len(q),'sc':sc,'zp':zp})
open(os.path.join(HERE,'yolo_weights.bin'),'wb').write(wb)
json.dump(wmeta,open(os.path.join(HERE,'yolo_wmeta.json'),'w'))
print('ops',len(ops),'vals',len(vals),'weights',len(weights),'bin',len(wb))
print('opset',sorted({o['t'] for o in ops}))
wv=set(weights.keys())
produced=set(o['o'][0] for o in ops)|set(x for o in ops for x in o['o'])
consts={}
for o in ops:
    for iv in o['i']:
        if iv in wv or iv in produced: continue
        # find original name for this vid
        name=[k for k,v in vals.items() if v==iv]
        if name and name[0] in init:
            a=init[name[0]]
            consts[str(iv)]={'s':list(a.shape),'d':a.astype(np.float32).ravel().tolist()}
json.dump(consts, open(os.path.join(HERE,'yolo_consts.json'),'w'))
json.dump({str(v):k for k,v in vals.items()}, open(os.path.join(HERE,'yolo_names.json'),'w'))
missing=[v for v in range(len(vals)) if str(v) not in allshapes and v not in wv and str(v) not in consts]
print('consts',len(consts),'missing',len(missing), missing[:10])
