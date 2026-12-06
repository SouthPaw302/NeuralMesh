"""Bounded, content-private completion recovery for conversational Cortex calls."""
import re
import time
def complete(request,prompt,system,budget=None,*,recover_unfinished=False):
    # No opt-in: preserve the original fixed structured-computation protocol.
    if budget is not None and (type(budget) is not int or budget not in (384,768)):
        raise ValueError("invalid conversational completion budget")
    attempts=[]
    limits=[384] if budget is None else [budget,768 if budget==384 else 1024]
    selected=None
    for i,limit in enumerate(limits):
        instruction=system
        if budget is not None:
            instruction+=" Cover every requested part concisely. Prefer a complete answer over exhaustive detail."
        if i:
            reason="reached its output limit" if selected['finish']=='length' else "ended with an unfinished sentence"
            instruction+=f" The previous attempt {reason}. Answer again from scratch, more concisely, covering each requested part. End the answer with a complete sentence and terminal punctuation."
        started=time.monotonic()
        try:
            result=request('/v1/chat/completions',{'model':'cortex','messages':[{'role':'system','content':instruction},{'role':'user','content':prompt}],'temperature':0,'max_tokens':limit,'seed':42,'chat_template_kwargs':{'enable_thinking':False}},timeout=210 if i else 180)
            choice=result['choices'][0]
            text=str(choice['message'].get('content') or '').strip()
            finish=choice.get('finish_reason')
            usage=result.get('usage') or {}
            tokens=usage.get('completion_tokens')
            attempts.append({'budget':limit,'finish':finish,'tokens':tokens if type(tokens) is int and tokens>=0 else None,'ms':round((time.monotonic()-started)*1000)})
            # Never splice fragments or certify truncated output.
            selected={'text':text,'finish':finish}
            unfinished=recover_unfinished and finish=='stop' and len(text)>70 and not re.search(r'''[.!?。]["'”’\])]*$''',text)
            if finish!='length' and not unfinished:break
        except Exception:
            if selected is None:raise
            attempts.append({'budget':limit,'finish':'error','tokens':None,'ms':round((time.monotonic()-started)*1000)})
            break
    return {**selected,'attempts':attempts}
