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
from onnx.reference.op_run import OpRun
from onnx import defs

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

# ONNX 1.17's reference evaluator does not register the opset-10
# scalar DequantizeLinear/QuantizeLinear implementations. Supply exactly
# those legacy contracts, without changing the graph or initializer bytes.
class DequantizeLinear(OpRun):
    op_domain = ""
    op_schema = defs.get_schema("DequantizeLinear", 10, "")
    def _run(self, x, x_scale, x_zero_point=None):
        assert x_scale.size == 1 and x_scale.dtype == np.float32
        assert x_zero_point is None or (x_zero_point.size == 1 and x_zero_point.dtype == x.dtype)
        z = 0 if x_zero_point is None else int(x_zero_point.item())
        return ((x.astype(np.float32) - np.float32(z)) * x_scale.reshape(()),)

class QuantizeLinear(OpRun):
    op_domain = ""
    op_schema = defs.get_schema("QuantizeLinear", 10, "")
    def _run(self, x, y_scale, y_zero_point=None):
        assert y_scale.size == 1 and y_scale.dtype == np.float32 and y_scale.item() > 0
        assert y_zero_point is None or y_zero_point.size == 1
        dtype = np.dtype(np.uint8) if y_zero_point is None else y_zero_point.dtype
        assert dtype in (np.dtype(np.uint8), np.dtype(np.int8))
        z = 0 if y_zero_point is None else int(y_zero_point.item())
        limits = np.iinfo(dtype)
        return (np.clip(np.rint(x / y_scale.reshape(())) + z, limits.min, limits.max).astype(dtype),)

def cpu_profile():
    info = Path("/proc/cpuinfo").read_text().split("\n\n",1)[0]
    fields = dict(line.split(":",1) for line in info.splitlines() if ":" in line)
    fields = {k.strip():v.strip() for k,v in fields.items()}
    flags = set(fields.get("flags","").split())
    return {"model":fields.get("model name","unknown"),"quantized_kernel_flags":sorted(flags & {"avx2","avx512f","avx512_vnni","avx_vnni","amx_int8","sse4_1"}),"numpy":np.__version__,"onnx":onnx.__version__,"ort":ort.__version__}

class PortableSession:
    def __init__(self, model):
        graph=onnx.load(model)
        version = next(x.version for x in graph.opset_import if x.domain=="")
        assert version==11, "Portable legacy operators are restricted to the locked opset-11 graph"
        self.runner=ReferenceEvaluator(graph,new_ops=[DequantizeLinear,QuantizeLinear],optimized=False)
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

def pooled(hidden,mask):
    mask=mask[...,None]
    mean=(hidden*mask).sum(axis=1)/mask.sum(axis=1)
    return mean/np.linalg.norm(mean,axis=1,keepdims=True)


def split(model_path, folder, fixtures=None):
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
    fixture_sha=None
    fixture_metrics=None
    if fixtures:
        cases=json.loads(fixtures.read_text())
        assert cases["schema"]=="stage25-minilm-fixtures-v1" and cases["revision"]==lock["revision"]
        assert cases["labels"]==["short","related","unrelated","truncated"]
        inputs={key:np.array(cases["inputs"][key],dtype=np.int64) for key in original}
        ids=inputs["input_ids"]
        assert ids.shape==(4,32)
        assert np.array_equal(inputs["attention_mask"].sum(axis=1)[-1:],np.array([32]))
        assert (inputs["attention_mask"][0]==0).any()
        fixture_sha=sha(fixtures)
    np.savez(folder/"inputs.npz",**inputs)
    # The locked full-model result remains the reference. A candidate boundary
    # is only admitted if both actual extracted graphs execute correctly.
    backend=os.environ.get("STAGE24_BACKEND","reference")
    full=session(model_path,backend)
    gold=full.run(outputs,{x.name:inputs[x.name] for x in full.get_inputs()})
    if fixtures:
        single={x.name:np.array(cases["single"][x.name],dtype=np.int64) for x in full.get_inputs()}
        unpadded=full.run(outputs,single)[0]
        batch_vector=pooled(gold[0],inputs["attention_mask"])[0]
        single_vector=pooled(unpadded,single["attention_mask"])[0]
        fixture_metrics={"padding_batch_max_abs_difference":float(np.max(np.abs(batch_vector-single_vector))),
                         "padding_batch_agreement":bool(np.allclose(batch_vector,single_vector,rtol=1e-4,atol=1e-4))}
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
            sa=session(folder/"left.onnx",backend)
            activation=sa.run(boundary,{x.name:inputs[x.name] for x in sa.get_inputs()})[0]
            assert activation.dtype==np.float32 and activation.shape==(*ids.shape,384)
            if fixtures:
                short_activation=sa.run(boundary,{x.name:single[x.name] for x in sa.get_inputs()})[0]
            del sa
            sb=session(folder/"right.onnx",backend)
            feed={**inputs,name:activation}
            result=sb.run(outputs,{x.name:feed[x.name] for x in sb.get_inputs()})
            if fixtures:
                short_feed={**single,name:short_activation}
                short_result=sb.run(outputs,{x.name:short_feed[x.name] for x in sb.get_inputs()})[0]
                np.testing.assert_allclose(unpadded,short_result,rtol=1e-4,atol=1e-4)
                short_vector=pooled(short_result,single["attention_mask"])[0]
                np.testing.assert_allclose(single_vector,short_vector,rtol=1e-4,atol=1e-4)
                fixture_metrics["single_split_max_abs_difference"]=float(np.max(np.abs(single_vector-short_vector)))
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
    meta={"run":os.environ["GITHUB_RUN_ID"],"commit":os.environ["GITHUB_SHA"],"model_sha":lock["sha256"],"model_bytes":Path(model_path).stat().st_size,"preflight_backend":backend,
          "cut":cut,"nodes":len(nodes),"boundary":boundary,"shared_initializer_bytes":shared,"right_inputs":right,"outputs":outputs,
          "left_sha":sha(folder/"left.onnx"),"right_sha":sha(folder/"right.onnx"),"inputs_sha":sha(folder/"inputs.npz"),
          "left_bytes":(folder/"left.onnx").stat().st_size,"right_bytes":(folder/"right.onnx").stat().st_size,
          "fixture_sha":fixture_sha,"fixture_metrics":fixture_metrics}
    (folder/"partition.json").write_text(json.dumps(meta))
    print(json.dumps(meta))

def infer(mode,model_path,folder):
    meta=json.loads((folder/"partition.json").read_text())
    assert meta["run"]==os.environ["GITHUB_RUN_ID"] and meta["commit"]==os.environ["GITHUB_SHA"]
    assert sha(folder/"inputs.npz")==meta["inputs_sha"]
    if meta.get("fixture_sha"):
        assert sha(folder/"text-fixtures.json")==meta["fixture_sha"]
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
    metrics={"mode":mode,"backend":backend,"cpu":cpu_profile(),"run":meta["run"],"commit":meta["commit"],"load_ms":(loaded-start)*1000,"inference_ms":elapsed*1000,
             "rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"output_sha":sha(out),"output_bytes":out.stat().st_size}
    (folder/(mode+"-metrics.json")).write_text(json.dumps(metrics))
    print(json.dumps(metrics))

def evaluate(folder):
    meta=json.loads((folder/"partition.json").read_text())
    metrics={m:json.loads((folder/(m+"-metrics.json")).read_text()) for m in ["baseline","left","recovery"]}
    for mode,m in metrics.items():
        assert m["run"]==meta["run"] and m["commit"]==meta["commit"] and sha(folder/(mode+"-output.npz"))==m["output_sha"]
        assert m["backend"]==meta["preflight_backend"]=="reference"
    assert sha(folder/"inputs.npz")==meta["inputs_sha"]
    if meta.get("fixture_sha"):
        assert sha(folder/"text-fixtures.json")==meta["fixture_sha"]
    with np.load(folder/"inputs.npz",allow_pickle=False) as inputs:
        mask=inputs["attention_mask"]
    with np.load(folder/"baseline-output.npz",allow_pickle=False) as full, np.load(folder/"recovery-output.npz",allow_pickle=False) as recovered:
        assert set(full.files)==set(recovered.files)
        delta=0.
        for key in full.files:
            np.testing.assert_allclose(full[key],recovered[key],rtol=1e-4,atol=1e-4)
            delta=max(delta,float(np.max(np.abs(full[key]-recovered[key]))))
        a,b=(pooled(x["last_hidden_state"],mask) for x in (full,recovered))
        np.testing.assert_allclose(a,b,rtol=1e-4,atol=1e-4)
        np.testing.assert_allclose(np.linalg.norm(b,axis=1),1,rtol=1e-4,atol=1e-4)
        def nearest(vectors):
            scores=vectors@vectors.T
            np.fill_diagonal(scores,-np.inf)
            return np.argmax(scores,axis=1)
        np.testing.assert_array_equal(nearest(a),nearest(b))
    # Audit the first result separately. The recovery job receives only the saved activation.
    dropped=json.loads((folder/"right-metrics.json").read_text())
    assert dropped["run"]==meta["run"] and dropped["commit"]==meta["commit"] and dropped["backend"]=="reference"
    assert dropped["output_sha"]==sha(folder/"right-output.npz")
    discarded_delta=0.
    with np.load(folder/"right-output.npz",allow_pickle=False) as original, np.load(folder/"recovery-output.npz",allow_pickle=False) as recovered:
        assert set(original.files)==set(recovered.files)
        for key in original.files:
            np.testing.assert_allclose(original[key],recovered[key],rtol=1e-4,atol=1e-4)
            discarded_delta=max(discarded_delta,float(np.max(np.abs(original[key]-recovered[key]))))
    report={"schema":"stage24-partition-pilot-v1","partition":meta,"runs":metrics,"max_abs_difference":delta,"output_agreement":True,
            "recovery":"first downstream computed completion deliberately discarded; replacement uses verified saved activation",
            "transport":"GitHub Actions artifact transfer, not streaming RPC",
            "backend":"ONNX ReferenceEvaluator with opset-10 scalar quantization compatibility; pinned original graph and weights; native cross-host run 47620255770 failed strict agreement","discarded_worker":dropped,
            "tolerance":{"rtol":1e-4,"atol":1e-4},"pooled_max_abs_difference":float(np.max(np.abs(a-b))),
            "nearest_neighbor_agreement":True,"tested_batch_shape":list(mask.shape),
            "discarded_recovery_max_abs_difference":discarded_delta,
            "discarded_recovery_identical_bytes":dropped["output_sha"]==metrics["recovery"]["output_sha"]}
    (folder/"partition-metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))

if __name__=="__main__":
    mode,folder,*rest=sys.argv[1:]
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    if mode=="split":split(Path(rest[0]),folder,Path(rest[1]) if len(rest)>1 else None)
    elif mode=="evaluate":evaluate(folder)
    else:infer(mode,Path(rest[0]),folder)
