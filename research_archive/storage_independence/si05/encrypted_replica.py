"""Nexus SI04 encrypted replica adapter; HS signatures are the trust root.

Provider-facing operations receive only ciphertext, owner-approved signed
metadata and public pins. Trusted owner restoration needs independent witness
callbacks and the PQ recovery identity. No production/cloud integration here.
"""
import json
import tempfile
from pathlib import Path

from hs_fabric import anchor
from hs_kernel.kernel import canonical, require
from hs_storage import signed_manifest as hs
from hs_storage.vault import _receipt, _destination, MAX_JSON_BYTES, parse_json
from manifest import pack, restore as restore_blobs

CIPHER = "object.age"
ENVELOPE = "signed-manifest.json"


def replicate(store, trust, envelope, ciphertext):
    """Copy already-encrypted bytes and a detached signed manifest into SI04."""
    env = hs.verify(envelope, trust)
    expect = hs.receipt_from_body(env["body"])
    require(_receipt(ciphertext if isinstance(ciphertext,Path) else Path(ciphertext)) == expect,
            "ciphertext_mismatch")
    # Temporary manifest only; never plaintext or signing/recovery keys.
    with tempfile.TemporaryDirectory(prefix="nexus-replica-manifest-") as d:
        p = Path(d) / ENVELOPE
        p.write_bytes(canonical(env).encode("ascii"))
        ref = pack(store, anchor.digest(env), {CIPHER:Path(ciphertext), ENVELOPE:p})
    files = ref["manifest"]["files"]
    require(files[CIPHER] == {"sha256":expect["ciphertext_sha256"],
                             "size":expect["ciphertext_bytes"]}
            and files[ENVELOPE]["sha256"] == anchor.digest(env),
            "replica_changed_while_copying")
    return ref


def recover(store, ref, trust, vault, destination, identity, attest, *,
            max_ciphertext_bytes, plaintext_sha256=None):
    """Restore through SI04, then authenticate and decrypt with HS.
    Outer provider metadata is not authority. Bound the temporary copy, then
    validate signed inner object/recipient and fresh independently pinned head.
    """
    dst = _destination(destination)
    require(type(max_ciphertext_bytes) is int and max_ciphertext_bytes > 0,
            "invalid_budget")
    require(type(ref) is dict and set(ref) == {"manifest","sha256"}, "outer_reference")
    m = ref["manifest"]
    require(type(m) is dict and type(m.get("files")) is dict
            and set(m["files"]) == {CIPHER,ENVELOPE}, "replica_layout")
    for name, cap in ((CIPHER,max_ciphertext_bytes),(ENVELOPE,MAX_JSON_BYTES)):
        entry = m["files"][name]
        require(type(entry) is dict and type(entry.get("size")) is int
                and 0 < entry["size"] <= cap, "replica_size_budget")
    with tempfile.TemporaryDirectory(prefix=".nexus-recovery-",dir=dst.parent) as d:
        scratch = Path(d)/"ciphertext"
        restore_blobs(store,m,ref["sha256"],scratch)
        env = hs.verify(parse_json((scratch/ENVELOPE).read_bytes()),trust)
        require(m["anchor"] == anchor.digest(env), "inner_manifest_binding")
        return hs.restore(vault,env,trust,scratch/CIPHER,dst,identity,attest,
                          plaintext_sha256=plaintext_sha256)
