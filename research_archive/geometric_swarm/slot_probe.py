import argparse,concurrent.futures,json,time,pathlib,statistics,subprocess
from backends import LlamaServer,EmbedCache,filehash
def main():
 p=argparse.ArgumentParser();p.add_argument("--cache",required=True);p.add_argument("--lock",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=pathlib.Path(a.out);out.mkdir(parents=True,exist_ok=True);lock=json.load(open(a.lock))
 cases=["Return JSON {\"answer\": 7}.","Return JSON {\"answer\": 9}.","Return JSON {\"answer\": 12}.","Return JSON {\"answer\": 5}."]
 results=[]
 for slots in [1,2,4]:
  s=LlamaServer("worker",a.cache,lock,slots=slots,threads=4,logs=out/"server-logs")
  try:
   s.start();t=time.perf_counter()
   with concurrent.futures.ThreadPoolExecutor(4) as ex:responses=list(ex.map(lambda q:s.complete("slot-probe",q,18,11),cases))
   vals=[m for _,m,_ in responses];result={"slots":slots,"physical_requests":4,"load_ms":s.load_ms,"elapsed_ms":(time.perf_counter()-t)*1000,"results":[{"answer":d,"metric":m}for d,m,_ in responses],"peak_sampled_rss_kib":max((m["rss_kib"] or 0)for m in vals),"correct":sum(d.get("answer")==v for (d,_,_),v in zip(responses,[7,9,12,5]))}
   results.append(result);print(json.dumps(result),flush=True)
  finally:s.close()
 cache=EmbedCache(a.cache,lock["embedding"],out/"embedding.sqlite")
 a1="The archive holds five red books.";a2="The archive holds five red books.";a3="The archive holds six red books."
 sim=cache.similarity(a1,a3);distinct=not cache.duplicate({"fact_key":"books","answer":5,"text":a1},{"fact_key":"books","answer":6,"text":a3})
 exact=cache.duplicate({"fact_key":"books","answer":5,"text":a1},{"fact_key":"books","answer":5,"text":a2})
 result={"slot_sweep":results,"embedding":{"same_text":exact,"contradiction_preserved":distinct,"contradiction_cosine":sim,"hits":cache.hit,"misses":cache.miss},"ollama":{"available":bool(__import__('shutil').which('ollama')),"qualified":False}}
 cache.close();(out/"GS02-SLOT-SWEEP.json").write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
