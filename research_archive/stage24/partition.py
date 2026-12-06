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

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def session(model):
    options=ort.SessionOptions()
    options.graph_optimization_level=ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    options.intra_op_num_threads=1
    options.inter_op_num_threads=1
    return ort.InferenceSession(str(model),sess_options=options,providers=["CPUExecutionProvider"])

def split(model_path, folder):
    lock=json.loads(Path("embedded/verified-model-lock.json").read_text())["embedding"]
    assert sha(model_path)==lock["sha256"]
    model=onnx.shape_inference.infer_shapes(onnx.load(model_path))
    nodes=list(model.graph.node)
    original=[x.name for x in model.graph.input]
    outputs=[x.name for x in model.graph.output]
    values={x.name:x for x in (*model.graph.value_info,*model.graph.input,*model.graph.output)}
    init={x.name for x in model.graph.initializer}
    def typed(name):
        if name not in values:return False
        t=values[name].type
        return t.HasField("tensor_type") and t.tensor_type.elem_type and t.tensor_type.HasField("shape")
    candidates=[]
    for cut in range(len(nodes)//3,2*len(nodes)//3):
        produced={s for n in nodes[:cut] for s in n.output if s}
        consumed={s for n in nodes[cut:] for s in n.input if s}
        boundary=sorted(produced & consumed)
        if not boundary or len(boundary)>20 or set(outputs)&produced or not all(typed(x) for x in boundary):
            continue
        right=boundary+sorted(set(original)&consumed)
        if any(x in init for x in right):continue
        candidates.append((abs(cut-len(nodes)/2)+len(boundary)*5,cut,boundary,right))
    if not candidates:raise ValueError("No typed boundary in locked graph")
    # Try balanced boundaries; every extracted model is checked, no synthetic replacement.
    for _,cut,boundary,right in sorted(candidates)[:12]:
        try:
            a=Extractor(model).extract_model(original,boundary)
            b=Extractor(model).extract_model(right,outputs)
            onnx.checker.check_model(a);onnx.checker.check_model(b)
            onnx.save(a,folder/"left.onnx");onnx.save(b,folder/"right.onnx")
            break
        except (ValueError,KeyError,onnx.checker.ValidationError):
            continue
    else:raise ValueError("No extractable typed boundary")
    inputs={}
    ids=np.array([[101,2023,2003,1037,3231,102],[101,1996,3000,2003,2204,102]],dtype=np.int64)
    for item in original:
        if item=="input_ids":inputs[item]=ids
        elif item=="attention_mask":inputs[item]=np.ones_like(ids)
        elif item=="token_type_ids":inputs[item]=np.zeros_like(ids)
        else:raise ValueError("Unexpected model input")
    np.savez(folder/"inputs.npz",**inputs)
    meta={"run":os.environ["GITHUB_RUN_ID"],"commit":os.environ["GITHUB_SHA"],"model_sha":lock["sha256"],"model_bytes":Path(model_path).stat().st_size,
          "cut":cut,"nodes":len(nodes),"boundary":boundary,"right_inputs":right,"outputs":outputs,
          "left_sha":sha(folder/"left.onnx"),"right_sha":sha(folder/"right.onnx"),"inputs_sha":sha(folder/"inputs.npz"),
          "left_bytes":(folder/"left.onnx").stat().st_size,"right_bytes":(folder/"right.onnx").stat().st_size}
    (folder/"partition.json").write_text(json.dumps(meta))
    print(json.dumps(meta))

def infer(mode,model_path,folder):
    meta=json.loads((folder/"partition.json").read_text())
    assert meta["run"]==os.environ["GITHUB_RUN_ID"] and meta["commit"]==os.environ["GITHUB_SHA"]
    assert sha(folder/"inputs.npz")==meta["inputs_sha"]
    target={"baseline":meta["model_sha"],"left":meta["left_sha"],"right":meta["right_sha"],"recovery":meta["right_sha"]}[mode]
    assert sha(model_path)==target
    with np.load(folder/"inputs.npz",allow_pickle=False) as inp:
        feed={key:inp[key] for key in inp.files}
    if mode in ("right","recovery"):
        prior=json.loads((folder/"left-metrics.json").read_text())
        assert prior["output_sha"]==sha(folder/"left-output.npz")
        assert prior["run"]==meta["run"] and prior["commit"]==meta["commit"]
        with np.load(folder/"left-output.npz",allow_pickle=False) as data:
            feed.update({key:data[key] for key in data.files})
    start=time.perf_counter();s=session(model_path);loaded=time.perf_counter()
    names=[x.name for x in s.get_outputs()]
    result=s.run(names,{x.name:feed[x.name] for x in s.get_inputs()})
    elapsed=time.perf_counter()-loaded
    assert all(np.isfinite(x).all() for x in result)
    out=folder/(mode+"-output.npz");np.savez(out,**dict(zip(names,result)))
    metrics={"mode":mode,"run":meta["run"],"commit":meta["commit"],"load_ms":(loaded-start)*1000,"inference_ms":elapsed*1000,
             "rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"output_sha":sha(out),"output_bytes":out.stat().st_size}
    (folder/(mode+"-metrics.json")).write_text(json.dumps(metrics))
    print(json.dumps(metrics))

def evaluate(folder):
    meta=json.loads((folder/"partition.json").read_text())
    metrics={m:json.loads((folder/(m+"-metrics.json")).read_text()) for m in ["baseline","left","recovery"]}
    for mode,m in metrics.items():
        assert m["run"]==meta["run"] and m["commit"]==meta["commit"] and sha(folder/(mode+"-output.npz"))==m["output_sha"]
    with np.load(folder/"baseline-output.npz",allow_pickle=False) as full, np.load(folder/"recovery-output.npz",allow_pickle=False) as recovered:
        assert set(full.files)==set(recovered.files)
        delta=0.
        for key in full.files:
            np.testing.assert_allclose(full[key],recovered[key],rtol=1e-4,atol=1e-4)
            delta=max(delta,float(np.max(np.abs(full[key]-recovered[key]))))
    report={"schema":"stage24-partition-pilot-v1","partition":meta,"runs":metrics,"max_abs_difference":delta,"output_agreement":True,
            "recovery":"first downstream job deliberately stopped before inference; replacement uses verified saved activation",
            "transport":"GitHub Actions artifact transfer, not streaming RPC"}
    (folder/"partition-metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))

if __name__=="__main__":
    mode,folder,*rest=sys.argv[1:]
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if mode=="split":split(Path(rest[0]),folder)
    elif mode=="evaluate":evaluate(folder)
    else:infer(mode,Path(rest[0]),folder)
