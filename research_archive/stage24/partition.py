"""Experiment on the locked MiniLM ONNX graph; public synthetic tokens only."""
import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path
import numpy as np
import onnx
from onnx.utils import Extractor
import onnxruntime as ort
from onnx.reference import ReferenceEvaluator
from types import SimpleNamespace

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class PortableSession:
    def __init__(self, model):
        graph=onnx.load(model)
        self.runner=ReferenceEvaluator(graph)
        self.inputs=[SimpleNamespace(name=x.name) for x in graph.graph.input]
        self.outputs=[SimpleNamespace(name=x.name) for x in graph.graph.output]
    def get_inputs(self):return self.inputs
    def get_outputs(self):return self.outputs
    def run(self,names,feed):return self.runner.run(names,feed)

def session(model,backend="native"):
    if backend=="reference":
        return PortableSession(model)
    if backend!="native":raise ValueError("Unknown backend")
    options=ort.SessionOptions()
    options.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    options.intra_op_num_threads=1
    options.inter_op_num_threads=1
    return ort.InferenceSession(str(model),sess_options=options,providers=["CPUExecutionProvider"])

def split(model_path, folder):
    lock=json.loads(Path("embedded/verified-model-lock.json").read_text())["embedding"]
    assert sha(model_path)==lock["sha256"]
    # The quantized exporter does not guarantee value_info at every internal
    # node. Select a single residual-stream boundary by graph dependencies,
    # rather than cutting the serialization order (which strands constants).
    model=onnx.shape_inference.infer_shapes(onnx.load(model_path))
    nodes=list(model.graph.node)
    original=[x.name for x in model.graph.input]
    outputs=[x.name for x in model.graph.output]
    values={x.name:x for x in (*model.graph.value_info,*model.graph.input,*model.graph.output)}
    init={x.name:x.ByteSize() for x in model.graph.initializer}
    producer={name:i for i,node in enumerate(nodes) for name in node.output if name}
    def ancestors(targets,stop=()):
        visited=set()
        pending=list(targets)
        stop=set(stop)
        while pending:
            name=pending.pop()
            if name in stop or name not in producer:
                continue
            index=producer[name]
            if index in visited:
                continue
            visited.add(index)
            pending.extend(nodes[index].input)
        return visited
    def weights(indices):
        return {x for i in indices for x in nodes[i].input if x in init}
    def size(names):
        return sum(init[n] for n in names)
    all_nodes=ancestors(outputs)
    total=size(weights(all_nodes))
    candidates=[]
    for i,node in enumerate(nodes):
        if i not in all_nodes or node.op_type not in ("Add","LayerNormalization","SkipLayerNormalization","Mul","Identity"):
            continue
        for name in node.output:
            if not name or name in outputs:
                continue
            label=(node.name+"/"+name).lower()
            norm=any(x in label for x in ("layernorm","layer_norm","layernormalization","layer_normalization"))
            v=values.get(name)
            typed=v is not None and v.type.HasField("tensor_type")
            if typed and v.type.tensor_type.elem_type not in (onnx.TensorProto.UNDEFINED,onnx.TensorProto.FLOAT):
                continue
            rank3=typed and v.type.tensor_type.HasField("shape") and len(v.type.tensor_type.shape.dim)==3
            if rank3:
                width=v.type.tensor_type.shape.dim[-1]
                if width.HasField("dim_value") and width.dim_value!=384:
                    continue
            elif not norm:
                continue
            if not norm and not ("encoder" in label or "layer" in label):
                continue
            left=ancestors([name])
            right_nodes=ancestors(outputs,[name])
            lw,rw=weights(left),weights(right_nodes)
            lb,rb=size(lw),size(rw)
            if not (0.05*total<lb<0.97*total and 0.05*total<rb<0.97*total):
                continue
            shared=size(lw & rw)
            if shared>0.20*total:
                continue
            score=max(lb,rb)/total+shared/total+(0 if norm else 0.10)
            candidates.append((score,i,name,lb,rb,shared))
    print("Partition graph:",json.dumps({"nodes":len(nodes),"weight_bytes":total,"candidate_count":len(candidates),"top":[[n,lb,rb] for _,_,n,lb,rb,_ in sorted(candidates)[:5]]}))
    if not candidates:
        raise ValueError("No nontrivial residual-stream partition")
    inputs={}
    ids=np.array([[101,2023,2003,1037,3231,102],[101,1996,3000,2003,2204,102]],dtype=np.int64)
    for item in original:
        if item=="input_ids":inputs[item]=ids
        elif item=="attention_mask":inputs[item]=np.ones_like(ids)
        elif item=="token_type_ids":inputs[item]=np.zeros_like(ids)
        else:raise ValueError("Unexpected model input")
    np.savez(folder/"inputs.npz",**inputs)
    # The locked full-model result remains the reference. A candidate boundary
    # is only admitted if both actual extracted graphs execute correctly.
    full=session(model_path)
    gold=full.run(outputs,{x.name:inputs[x.name] for x in full.get_inputs()})
    del full
    chosen=None
    for _,cut,name,lb,rb,shared in sorted(candidates)[:16]:
        try:
            candidate=onnx.ModelProto()
            candidate.CopyFrom(model)
            # MiniLM's residual stream is float32 [batch, sequence, 384].
            # This annotation changes no operator or weight, and is validated
            # by executing the real prefix and suffix before admission.
            annotation=onnx.helper.make_tensor_value_info(name,onnx.TensorProto.FLOAT,["batch","sequence",384])
            old=next((v for v in candidate.graph.value_info if v.name==name),None)
            if old is None:candidate.graph.value_info.append(annotation)
            else:old.CopyFrom(annotation)
            boundary=[name]
            right=original+boundary
            a=Extractor(candidate).extract_model(original,boundary)
            b=Extractor(candidate).extract_model(right,outputs)
            onnx.checker.check_model(a);onnx.checker.check_model(b)
            assert a.ByteSize()<lock["bytes"] and b.ByteSize()<lock["bytes"]
            onnx.save(a,folder/"left.onnx");onnx.save(b,folder/"right.onnx")
            sa=session(folder/"left.onnx")
            activation=sa.run(boundary,{x.name:inputs[x.name] for x in sa.get_inputs()})[0]
            assert activation.dtype==np.float32 and activation.shape==(*ids.shape,384)
            del sa
            sb=session(folder/"right.onnx")
            feed={**inputs,name:activation}
            result=sb.run(outputs,{x.name:feed[x.name] for x in sb.get_inputs()})
            del sb
            for expected,actual in zip(gold,result):
                np.testing.assert_allclose(expected,actual,rtol=1e-4,atol=1e-4)
            chosen=(cut,boundary,right,shared)
            break
        except Exception as error:
            print("Rejected boundary:",name,type(error).__name__,str(error)[:300])
    if chosen is None:
        raise ValueError("No executable weight-preserving residual-stream partition")
    cut,boundary,right,shared=chosen
    meta={"run":os.environ["GITHUB_RUN_ID"],"commit":os.environ["GITHUB_SHA"],"model_sha":lock["sha256"],"model_bytes":Path(model_path).stat().st_size,
          "cut":cut,"nodes":len(nodes),"boundary":boundary,"shared_initializer_bytes":shared,"right_inputs":right,"outputs":outputs,
          "left_sha":sha(folder/"left.onnx"),"right_sha":sha(folder/"right.onnx"),"inputs_sha":sha(folder/"inputs.npz"),
          "left_bytes":(folder/"left.onnx").stat().st_size,"right_bytes":(folder/"right.onnx").stat().st_size}
    (folder/"partition.json").write_text(json.dumps(meta))
    print(json.dumps(meta))

def infer(mode,model_path,folder):
    meta=json.loads((folder/"partition.json").read_text())
    assert meta["run"]==os.environ["GITHUB_RUN_ID"] and meta["commit"]==os.environ["GITHUB_SHA"]
    assert sha(folder/"inputs.npz")==meta["inputs_sha"]
    backend=os.environ.get("STAGE24_BACKEND","reference")
    if mode=="native-control":backend="native"
    target={"baseline":meta["model_sha"],"left":meta["left_sha"],"right":meta["right_sha"],"recovery":meta["right_sha"],"native-control":meta["model_sha"]}[mode]
    assert sha(model_path)==target
    with np.load(folder/"inputs.npz",allow_pickle=False) as inp:
        feed={key:inp[key] for key in inp.files}
    if mode in ("right","recovery"):
        prior=json.loads((folder/"left-metrics.json").read_text())
        assert prior["output_sha"]==sha(folder/"left-output.npz")
        assert prior["run"]==meta["run"] and prior["commit"]==meta["commit"] and prior["backend"]==backend
        with np.load(folder/"left-output.npz",allow_pickle=False) as data:
            feed.update({key:data[key] for key in data.files})
    start=time.perf_counter();s=session(model_path,backend);loaded=time.perf_counter()
    names=[x.name for x in s.get_outputs()]
    result=s.run(names,{x.name:feed[x.name] for x in s.get_inputs()})
    elapsed=time.perf_counter()-loaded
    assert all(np.isfinite(x).all() for x in result)
    out=folder/(mode+"-output.npz");np.savez(out,**dict(zip(names,result)))
    metrics={"mode":mode,"backend":backend,"run":meta["run"],"commit":meta["commit"],"load_ms":(loaded-start)*1000,"inference_ms":elapsed*1000,
             "rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"output_sha":sha(out),"output_bytes":out.stat().st_size}
    (folder/(mode+"-metrics.json")).write_text(json.dumps(metrics))
    print(json.dumps(metrics))

def evaluate(folder):
    meta=json.loads((folder/"partition.json").read_text())
    metrics={m:json.loads((folder/(m+"-metrics.json")).read_text()) for m in ["baseline","left","recovery"]}
    for mode,m in metrics.items():
        assert m["run"]==meta["run"] and m["commit"]==meta["commit"] and sha(folder/(mode+"-output.npz"))==m["output_sha"]
        assert m["backend"]=="reference"
    with np.load(folder/"baseline-output.npz",allow_pickle=False) as full, np.load(folder/"recovery-output.npz",allow_pickle=False) as recovered:
        assert set(full.files)==set(recovered.files)
        delta=0.
        for key in full.files:
            np.testing.assert_allclose(full[key],recovered[key],rtol=1e-4,atol=1e-4)
            delta=max(delta,float(np.max(np.abs(full[key]-recovered[key]))))
    report={"schema":"stage24-partition-pilot-v1","partition":meta,"runs":metrics,"max_abs_difference":delta,"output_agreement":True,
            "recovery":"first downstream computed completion deliberately discarded; replacement uses verified saved activation",
            "transport":"GitHub Actions artifact transfer, not streaming RPC",
            "backend":"ONNX ReferenceEvaluator, pinned original graph and weights; native cross-host run 47620255770 failed strict agreement",
            "tolerance":{"rtol":1e-4,"atol":1e-4}}
    (folder/"partition-metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))

if __name__=="__main__":
    mode,folder,*rest=sys.argv[1:]
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if mode=="split":split(Path(rest[0]),folder)
    elif mode=="evaluate":evaluate(folder)
    else:infer(mode,Path(rest[0]),folder)
