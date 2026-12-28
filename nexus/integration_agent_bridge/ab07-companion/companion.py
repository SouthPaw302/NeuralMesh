"""Bounded first-party Antigravity CLI invocation for a Nexus research operator.
This is not an OAuth client: authorization and token storage belong to agy.
"""
import argparse, json, os, subprocess, sys, uuid
from pathlib import Path

def invoke(binary: Path, home: Path, workspace: Path, prompt: str, timeout: int, conversation: str | None = None):
    binary, home, workspace = (p.resolve(strict=True) for p in (binary, home, workspace))
    if not binary.is_file() or not os.access(binary, os.X_OK) or not home.is_dir() or not workspace.is_dir():
        raise ValueError("invalid binary, home or workspace")
    if not 1 <= timeout <= 180 or not 1 <= len(prompt.encode()) <= 12000:
        raise ValueError("invalid timeout or prompt size")
    if conversation:
        conversation = str(uuid.UUID(conversation))
    # Exclude unrelated API tokens from the companion's environment.
    env = {k: v for k,v in os.environ.items() if k in {
        "PATH","LANG","LC_ALL","LC_CTYPE","TERM","TMPDIR","SSL_CERT_FILE",
        "SSL_CERT_DIR","HTTPS_PROXY","HTTP_PROXY","NO_PROXY","ALL_PROXY",
        "https_proxy","http_proxy","no_proxy","all_proxy","DBUS_SESSION_BUS_ADDRESS","XDG_RUNTIME_DIR"
    }}
    env["HOME"] = str(home)
    status = subprocess.run([str(binary),"login","--status"],cwd=workspace,env=env,capture_output=True,text=True,timeout=25)
    if status.returncode:
        raise RuntimeError("official agy login not available; authorize in the CLI")
    argv=[str(binary),"--no-server","--sandbox","--mode","plan",
          "--disable-slash-commands","--print-timeout",f"{timeout}s",
          "--output-format","json"]
    if conversation:
        argv += ["--conversation",conversation]
    argv += ["-p",prompt]
    p=subprocess.run(argv,cwd=workspace,env=env,capture_output=True,text=True,timeout=timeout+30)
    if p.returncode:
        raise RuntimeError(f"official CLI failed (exit {p.returncode}); review locally")
    result=json.loads(p.stdout)
    if result.get("status")!="SUCCESS" or not isinstance(result.get("response"),str):
        raise RuntimeError("no successful companion response")
    return {k:result[k] for k in ("conversation_id","status","response","duration_seconds","num_turns","usage") if k in result}

def main():
    ap=argparse.ArgumentParser(description="Invoke first-party agy in a scoped review workspace")
    ap.add_argument("--binary",required=True,type=Path)
    ap.add_argument("--home",required=True,type=Path)
    ap.add_argument("--workspace",required=True,type=Path)
    ap.add_argument("--timeout",type=int,default=90)
    ap.add_argument("--conversation")
    prompt=ap.add_mutually_exclusive_group(required=True)
    prompt.add_argument("--prompt")
    prompt.add_argument("--prompt-file",type=Path)
    a=ap.parse_args()
    body=a.prompt if a.prompt is not None else a.prompt_file.read_text(encoding="utf-8")
    print(json.dumps(invoke(a.binary,a.home,a.workspace,body,a.timeout,a.conversation),ensure_ascii=False))
if __name__=="__main__":
    main()
