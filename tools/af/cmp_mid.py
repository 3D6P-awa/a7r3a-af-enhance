# -*- coding: utf-8 -*-
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'pylibs'))
import onnx, onnxruntime as ort
from onnx import numpy_helper, helper
vid = int(sys.argv[1])
names = json.load(open(os.path.join(HERE, 'yolo_names.json')))
name = names[str(vid)]
m = onnx.load(os.path.join(HERE, 'samples', 'exp_yolov8n_int8.onnx')); g = m.graph
init = {t.name: numpy_helper.to_array(t) for t in g.initializer}
rewire={}; extra={}
for n in g.node:
    if n.op_type=='QuantizeLinear': rewire[n.output[0]]=n.input[0]
    elif n.op_type=='DequantizeLinear':
        q=init.get(n.input[0])
        if q is not None and q.dtype in (np.int8,np.uint8,np.int32):
            sc=init[n.input[1]]; zp=init[n.input[2]] if len(n.input)>2 else 0
            if np.ndim(sc)==1: sc=sc.reshape((q.shape[0],)+(1,)*(q.ndim-1))
            if np.ndim(zp)==1: zp=zp.reshape((q.shape[0],)+(1,)*(q.ndim-1))
            nn=n.input[0]+'_fp32'; extra[nn]=((q.astype(np.float32)-zp)*sc).astype(np.float32); rewire[n.output[0]]=nn
        else: rewire[n.output[0]]=n.input[0]
def resolve(v):
    seen=set()
    while v in rewire and v not in seen: seen.add(v); v=rewire[v]
    return v
nodes=[helper.make_node(n.op_type,[resolve(i) if i else '' for i in n.input],list(n.output),name=n.name,
       **{a.name:helper.get_attribute_value(a) for a in n.attribute}) for n in g.node if n.op_type not in ('QuantizeLinear','DequantizeLinear')]
init.update(extra)
allout=[o for n in nodes for o in n.output if o]
cg=helper.make_graph(nodes,'c',list(g.input),[helper.make_tensor_value_info(o,onnx.TensorProto.FLOAT,None) for o in allout],
     list(g.initializer)+[numpy_helper.from_array(v,k) for k,v in extra.items()])
cm=helper.make_model(cg,opset_imports=m.opset_import)
s=ort.InferenceSession(cm.SerializeToString(),providers=['CPUExecutionProvider'])
a=np.fromfile(os.path.join(HERE,'input320.raw'),np.float32).reshape(1,3,320,320)
res=s.run(None,{g.input[0].name:a})
idx=allout.index(name)
ref=res[idx]
out=np.fromfile(os.path.join(HERE,'out.bin'),np.float32)
if out.size!=ref.size: print('SIZE MISMATCH',out.size,ref.size); sys.exit()
d=np.abs(out-ref.reshape(-1))
print('vid',vid,name,'shape',ref.shape,'maxdiff',float(d.max()),'meandiff',float(d.mean()))
