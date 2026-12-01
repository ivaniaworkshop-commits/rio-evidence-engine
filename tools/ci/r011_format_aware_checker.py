#!/usr/bin/env python3
"""RIO E04 R011: format-aware seven-file companion, never R007 authority."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import pickle
import pickletools
import re
import resource
import subprocess
import sys
import zipfile

VERSION = "RIO_E04_R011_FORMAT_AWARE/1.0"
REPO = "ivaniaworkshop-commits/rio-evidence-engine"
REPO_ID = 1440005158
CANDIDATE = "9efb59c2c654d120eec47b6c70d1d8b20cf3ce70"
TREE = "4ab1e36e9d3f23c0ae8983477ad938954efd150f"
MANIFEST_SHA256 = "96707afc30641d596a2aa8b80740200f827e6602c2c3e11012a265d6a2045b02"
SCANNER_R007_SHA256 = "e891dcb956da328ec6c4d1cbaaff78d576d1f835dd92abeb7fab40e9b3ef0b1a"
PINS = {
 "evaluation/semantic_fixture.jsonl": ("ccacc929761d2cb841f0b187a939198cf8f05660374a668e4d9f7b18a29cd0d2",12787,28),
 "model/byte_gru.pt": ("a190c30ef90aa4bf21d92036d388c9c272fda73e7869f507648a6d053bb1ec29",72734,7),
 "model/extraction_gru.pt": ("71515bb4638bfe9e6fce922c7242746092a5a35920d8673bf74719eb473ecbfa",72940,7),
 "model/weighted_extraction_gru.pt": ("828555a6cc298d62f2549516721088a52eca2c38a51268d13c5f18cc7f24fb95",73121,7),
 "training/answer_matrix.jsonl": ("067a0ecff1d59f2b7b8c1807e45652850729fa811cf9ae29155e14dc4577fca3",111702,128),
 "training/extraction_dev.jsonl": ("5d71ad4b3292b1ce3c940e71df1416e879d7808dcab5de841c80b3a832a95b1f",69735,94),
 "training/extraction_train.jsonl": ("73f66636a300783aee948c0061cf3d7cf64452355d9c4efb776fa70a284c7994",250732,330)
}
MAX_JSONL_BYTES = 400000
MAX_PT_BYTES = 131072
MAX_LINE_BYTES = 8192
MAX_JSON_DEPTH = 64
MAX_ZIP_UNCOMPRESSED = 1024 * 1024
MAX_PICKLE_BYTES = 32768
MAX_ZIP_RATIO = 200
MAX_TENSOR_ELEMENTS = 20000
MAX_TORCH_SECONDS = 35
SHAPES = {
 "embedding.weight":(256,16),"gru.weight_ih_l0":(96,16),
 "gru.weight_hh_l0":(96,32),"gru.bias_ih_l0":(96,),
 "gru.bias_hh_l0":(96,),"output.weight":(256,32),
 "output.bias":(256,)
}
ALLOWED_GLOBALS = {"collections OrderedDict", "torch._utils _rebuild_tensor_v2", "torch FloatStorage"}
ROW_FIELDS = {
 "semantic": {"case_id","family","text","expected","provenance"},
 "answer": {"case_id","topology","tasks","durations","split","provenance","reference"},
 "extraction": {"case_id","split","kind","family","text","expected","target","graph_signature","provenance"}
}
class FormatError(ValueError):
    pass

def need(cond, code):
    if not cond: raise FormatError(code)
def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
def duplicates(pairs):
    result={}
    for key,val in pairs:
        need(key not in result, "JSON_DUPLICATE_KEY")
        result[key]=val
    return result
def depth_ok(v, depth=0):
    need(depth <= MAX_JSON_DEPTH, "JSON_DEPTH")
    if isinstance(v,dict):
        for x in v.values(): depth_ok(x,depth+1)
    elif isinstance(v,list):
        for x in v: depth_ok(x,depth+1)
def decode_json(raw: bytes):
    need(len(raw)<=MAX_LINE_BYTES, "JSON_LINE_TOO_LARGE")
    try: v=json.loads(raw.decode("utf8"),object_pairs_hook=duplicates,parse_constant=lambda x: (_ for _ in ()).throw(FormatError("JSON_NONFINITE")))
    except (UnicodeDecodeError,json.JSONDecodeError) as exc:raise FormatError("JSON_INVALID") from exc
    depth_ok(v)
    return v

def safe_text(v,max_len=4096):
    need(isinstance(v,str) and bool(v.strip()) and len(v.encode("utf8"))<=max_len,"TEXT_INVALID")

def graph(g):
    need(type(g) is dict and set(g)=={"tasks","durations"},"GRAPH_SCHEMA")
    tasks=g["tasks"];durations=g["durations"]
    need(type(tasks) is list and 1<=len(tasks)<=16 and type(durations) is dict,"GRAPH_SIZE")
    ids=[];deps={}
    for t in tasks:
        need(type(t) is dict and set(t).issubset({"id","depends_on"}) and "id" in t,"TASK_SCHEMA")
        ident=t["id"];safe_text(ident,40);need(ident not in ids,"TASK_DUPLICATE")
        dep=t.get("depends_on",[])
        need(type(dep) is list and all(type(x) is str for x in dep),"DEPENDENCY_SCHEMA")
        need(len(dep)==len(set(dep)) and len(dep)<=16,"DEPENDENCY_DUPLICATE")
        ids.append(ident);deps[ident]=dep
    need(set(durations)==set(ids),"DURATION_COVERAGE")
    for x in ids:
        need(type(durations[x]) is int and 0<=durations[x]<=10000000,"DURATION_INVALID")
        need(x not in deps[x] and set(deps[x])<=set(ids),"DEPENDENCY_UNKNOWN")
    visiting=set();done={}
    def longest(node):
        if node in done:return done[node]
        need(node not in visiting,"GRAPH_CYCLE")
        visiting.add(node)
        result=durations[node]+max((longest(x) for x in deps[node]),default=0)
        visiting.remove(node);done[node]=result
        return result
    longest_value=max(longest(x) for x in ids)
    return longest_value,sum(durations.values()),ids,deps

def graph_signature(g):
    # Independent isomorphism signature oracle for the four-node extraction corpus.
    _,_,ids,deps=graph(g)
    need(len(ids)==4,"SIGNATURE_GRAPH_N_NOT_4")
    ids=sorted(ids);edges={(p,x) for x in ids for p in deps[x]}
    forms=[]
    for perm in itertools.permutations(range(len(ids))):
        m=dict(zip(ids,perm))
        forms.append(tuple(sorted((m[a],m[b]) for a,b in edges)))
    return json.dumps([len(ids),min(forms)],separators=(",",":"))

def validate_jsonl_bytes(path, raw):
    need(path in PINS and path.endswith(".jsonl"),"FILE_NOT_PINNED_JSONL")
    need(len(raw)<=MAX_JSONL_BYTES and raw.endswith(b"\n") and b"\r" not in raw,"JSONL_BOUNDS_OR_NEWLINE")
    lines=raw.splitlines()
    need(0<len(lines)<=500,"JSONL_ROWS_BOUNDS")
    if path.startswith("evaluation/"):kind="semantic"
    elif path.endswith("answer_matrix.jsonl"):kind="answer"
    else:kind="extraction"
    observed=set();texts=set();signatures=set();counts={"supported":0,"unsupported":0}
    for line in lines:
        row=decode_json(line)
        need(type(row) is dict and set(row)==ROW_FIELDS[kind],"JSONL_RECORD_SCHEMA")
        ident=row["case_id"];safe_text(ident,70);need(ident not in observed,"CASE_ID_DUPLICATE");observed.add(ident)
        if kind=="semantic":
            need(re.fullmatch(r"TEXT-\d{3}",ident) is not None,"SEMANTIC_CASE_ID")
            safe_text(row["family"],100);safe_text(row["text"],4096)
            norm=" ".join(row["text"].casefold().split());need(norm not in texts,"TEXT_DUPLICATE_NORMALIZED");texts.add(norm)
            need(row["provenance"] in {"AUTHORED_PUBLIC_NOT_REAL_USERS_NOT_TRAINING_DATA","AUTHORED_PUBLIC_NEGATIVE_CASE"},"SEMANTIC_PROVENANCE")
            if row["expected"] is not None:graph(row["expected"]);counts["supported"]+=1
            else:counts["unsupported"]+=1
        if kind=="answer":
            need(re.fullmatch(r"SCHED-\d{3}",ident) is not None,"ANSWER_CASE_ID")
            need(row["split"] in ("practice","holdout"),"ANSWER_SPLIT")
            need(row["topology"] in ("parallel","tests_after_build","build_after_tests","independent_tests"),"ANSWER_TOPOLOGY")
            need(row["provenance"]=="AUTHORED_SYNTHETIC_NOT_HUMAN_USAGE","ANSWER_PROVENANCE")
            info={"tasks":row["tasks"],"durations":row["durations"]}
            longest,total,ids,deps=graph(info)
            ref=row["reference"];need(type(ref) is dict and set(ref)=={"case_id","critical_path_minutes","single_worker_minutes","path","explanation","scope"},"ANSWER_REFERENCE_SCHEMA")
            need(ref["case_id"]==ident and type(ref["critical_path_minutes"]) is int and type(ref["single_worker_minutes"]) is int and ref["critical_path_minutes"]==longest and ref["single_worker_minutes"]==total,"ANSWER_ORACLE_MISMATCH")
            need(ref["scope"]=="AUTHORED_SCENARIO_DETERMINISTIC_REFERENCE_NOT_USER_MASTERY","ANSWER_REFERENCE_PROVENANCE")
            safe_text(ref["explanation"],1024)
            p=ref["path"];need(type(p) is list and 1<=len(p)<=len(ids) and len(set(p))==len(p) and all(x in ids for x in p),"ANSWER_PATH_SCHEMA")
            need(sum(row["durations"][x] for x in p)==longest,"ANSWER_PATH_LENGTH")
            need(all(p[i-1] in deps[p[i]] for i in range(1,len(p))),"ANSWER_PATH_LINK")
            counts["supported"]+=1
        if kind=="extraction":
            need(re.fullmatch(r"EXTRACT-\d{4}",ident) is not None,"EXTRACTION_CASE_ID")
            expected_split="dev" if "extraction_dev" in path else "train"
            need(row["split"]==expected_split,"EXTRACTION_SPLIT")
            need(row["kind"] in ("supported","unsupported"),"EXTRACTION_KIND")
            safe_text(row["family"],100);safe_text(row["text"],4096)
            need(row["provenance"]==("AUTHORED_SYNTHETIC_NOT_HUMAN_USAGE" if row["kind"]=="supported" else "AUTHORED_SYNTHETIC_NEGATIVE"),"EXTRACTION_PROVENANCE")
            norm=" ".join(row["text"].casefold().split());need(norm not in texts,"TEXT_DUPLICATE_NORMALIZED");texts.add(norm)
            if row["kind"]=="supported":
                need(row["expected"] is not None and isinstance(row["target"],str) and isinstance(row["graph_signature"],str),"EXTRACTION_SUPPORTED_SCHEMA")
                graph(row["expected"])
                tgt=decode_json(row["target"].encode("utf8"))
                need(tgt==row["expected"],"EXTRACTION_TARGET_REFERENCE_MISMATCH")
                need(graph_signature(row["expected"])==row["graph_signature"],"EXTRACTION_SIGNATURE_MISMATCH")
                signatures.add(row["graph_signature"]);counts["supported"]+=1
            else:
                need(row["expected"] is None and row["target"]=="ABSTAIN" and row["graph_signature"] is None,"EXTRACTION_UNSUPPORTED_SCHEMA")
                counts["unsupported"]+=1
    return {"rows":len(lines),"counts":counts,"case_ids":sorted(observed),"normalized_text":sorted(texts),"signatures":sorted(signatures)}

def static_pt_bytes(path,raw):
    need(path in PINS and path.endswith(".pt"),"FILE_NOT_PINN_PT")
    need(len(raw)<=MAX_PT_BYTES and len(raw)>=100,"PT_SIZE_BOUND")
    import io
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=z.infolist();names=[m.filename for m in members]
            need(len(names)==len(set(names)) and len(names)<=24,"PT_MEMBER_DUPLICATE_OR_LIMIT")
            prefix=Path(path).stem
            allow={f"{prefix}/{x}" for x in ("data.pkl","byteorder","version",".format_version",".storage_alignment",".data/serialization_id")}
            allow|={f"{prefix}/data/{i}" for i in range(7)}
            need(set(names)<=allow and f"{prefix}/data.pkl" in names,"PT_MEMBER_ALLOWLIST")
            need(all(m.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) and not ((m.external_attr>>16)&0o170000)==0o120000 for m in members),"PT_ZIP_TYPE")
            need(sum(m.file_size for m in members)<=MAX_ZIP_UNCOMPRESSED,"PT_DECOMPRESSED_BUDGET")
            need(all(m.file_size<=MAX_ZIP_UNCOMPRESSED and (m.file_size/max(1,m.compress_size))<=MAX_ZIP_RATIO for m in members),"PT_ZIP_RATIO")
            need(z.testzip() is None,"PT_CRC_ERROR")
            pkl=z.read(f"{prefix}/data.pkl");need(len(pkl)<=MAX_PICKLE_BYTES,"PT_PICKLE_LIMIT")
            ops=list(pickletools.genops(pkl));need(len(ops)<=10000,"PT_PICKLE_OP_LIMIT")
            globals_=[a for op,a,pos in ops if op.name=="GLOBAL"]
            need("STACK_GLOBAL" not in {op.name for op,a,pos in ops} and set(globals_)<=ALLOWED_GLOBALS,"PT_UNTRUSTED_GLOBAL")
            need(set(globals_)==ALLOWED_GLOBALS,"PT_GLOBAL_PROFILE_DRIFT")
            return {"zip_members":len(members),"pickle_opcode_count":len(ops),"pickle_globals":sorted(set(globals_)),"zip_crc":"PASS"}
    except (zipfile.BadZipFile,EOFError,pickle.UnpicklingError,ValueError) as exc:
        if isinstance(exc,FormatError):raise
        raise FormatError("PT_FORMAT_OR_PICKLE_ERROR") from exc

def pt_worker(path,expected_digest):
    import torch
    p=Path(path)
    need(sha(p.read_bytes())==expected_digest,"PT_WORKER_DIGEST_MISMATCH")
    obj=torch.load(p,map_location="cpu",weights_only=True)
    stem=p.stem
    need(type(obj) is dict and set(obj)==({"state_dict","architecture"} if stem=="byte_gru" else {"state_dict","architecture","task","eos_byte"}),"PT_TOP_SCHEMA")
    need(obj["architecture"]=="embedding16_gru32_byte256_v1","PT_ARCHITECTURE_MISMATCH")
    if stem!="byte_gru":
        need(obj["task"]==("EXPERIMENTAL_GRAPH_EXTRACTION_SFT" if stem=="extraction_gru" else "WEIGHT_SCALING_EXPERIMENT_NOT_PROMOTED") and obj["eos_byte"]==0,"PT_TASK_PROVENANCE")
    state=obj["state_dict"]
    need(set(state)==set(SHAPES),"PT_STATE_KEYS")
    total=0;shape={}
    for k,t in state.items():
        need(type(t) is torch.Tensor and tuple(t.shape)==SHAPES[k] and t.dtype==torch.float32 and t.device.type=="cpu","PT_TENSOR_SCHEMA")
        need(bool(torch.isfinite(t).all().item()),"PT_NONFINITE_TENSOR")
        total+=t.numel();shape[k]=list(t.shape)
    need(total==17344 and total<=MAX_TENSOR_ELEMENTS,"PT_PARAM_BUDGET")
    return {"torch_version":torch.__version__,"weights_only":True,"tensor_count":len(state),"parameter_count":total,"finite":True,"shapes":shape}

def no_core_mutation(root):
    def git(arg):
        p=subprocess.run(["git","-C",str(root),*arg],text=True,capture_output=True,timeout=15)
        need(p.returncode==0,"GIT_REF_UNAVAILABLE")
        return p.stdout.strip()
    need(git(["rev-parse","HEAD"])==CANDIDATE,"CANDIDATE_SHA_MISMATCH")
    need(git(["rev-parse","HEAD^{tree}"])==TREE,"CANDIDATE_TREE_MISMATCH")
    need(git(["status","--porcelain"])=="","CANDIDATE_DIRTY")
    rem=git(["remote","get-url","origin"]).rstrip("/")
    need(rem in {"https://github.com/"+REPO,"https://github.com/"+REPO+".git","git@github.com:"+REPO+".git"},"REPOSITORY_SCOPE_MISMATCH")

def run_worker(script,path,digest):
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(30,30))
        resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
        resource.setrlimit(resource.RLIMIT_AS,(6*1024**3,6*1024**3))
    result=subprocess.run([sys.executable,str(script),"--worker",str(path),digest],cwd="/tmp",env={"PYTHONDONTWRITEBYTECODE":"1","PATH":os.environ.get("PATH","/usr/bin:/bin")},capture_output=True,text=True,timeout=MAX_TORCH_SECONDS,stdin=subprocess.DEVNULL,preexec_fn=limits)
    need(result.returncode==0,"PT_RESTRICTED_WORKER_FAILURE")
    return json.loads(result.stdout)

def pin_inputs(root,index):
    # Verify all seven exact bytes before opening ANY PyTorch checkpoint.
    verified={}
    for path,(digest,size,rows) in PINS.items():
        fp=root/path
        need(not fp.is_symlink() and fp.is_file() and fp.resolve().is_relative_to(root.resolve()),"FILE_PATH_BOUNDARY")
        raw=fp.read_bytes()
        need(len(raw)==size and sha(raw)==digest,"PINNED_BYTES_MISMATCH")
        need(index[path]["bytes"]==size and index[path]["sha256"]==digest,"MANIFEST_SEVEN_ENTRY_MISMATCH")
        verified[path]=raw
    return verified

def verify(root,script):
    no_core_mutation(root)
    manifest_bytes=(root/"MANIFEST.json").read_bytes()
    need(sha(manifest_bytes)==MANIFEST_SHA256,"MANIFEST_SHA_MISMATCH")
    manifest=json.loads(manifest_bytes,object_pairs_hook=duplicates)
    depth_ok(manifest)
    need(type(manifest) is dict and type(manifest.get("files")) is list,"MANIFEST_SCHEMA")
    index={m["path"]:m for m in manifest["files"]}
    need(len(index)==len(manifest["files"]),"MANIFEST_DUPLICATE_PATH")
    verified=pin_inputs(root,index)
    report={"schema":VERSION,"repo":REPO,"repository_id":REPO_ID,"candidate_sha":CANDIDATE,"tree_sha":TREE,"manifest_sha256":MANIFEST_SHA256,"checker_source_sha256":sha(script.read_bytes()),"scanner_r007":"REVIEW_PRESERVED","r007_seven_reviews_rewritten":False,"signed_authority":"NOT_PROVIDED","files":[]}
    cross={}
    for path,(digest,size,rows) in PINS.items():
        fp=root/path
        raw=verified[path]
        r={"path":path,"bytes":size,"sha256":digest,"format":"pt" if path.endswith(".pt") else "jsonl","provenance":"CANDIDATE_BYTES_EXACT_SHA","adjudication":"SUPPLEMENTAL_ONLY_R007_REVIEW_PRESERVED"}
        if path.endswith(".pt"):
            r["static"]=static_pt_bytes(path,raw)
            r["restricted"]=run_worker(script,fp,digest)
        else:
            detail=validate_jsonl_bytes(path,raw)
            need(detail["rows"]==rows,"JSONL_ROW_COUNT_PIN")
            r["counts"]=detail["counts"]
            cross[path]=detail
        report["files"].append(r)
    dev=cross["training/extraction_dev.jsonl"];train=cross["training/extraction_train.jsonl"];eval_=cross["evaluation/semantic_fixture.jsonl"]
    need(not (set(dev["case_ids"])&set(train["case_ids"])),"CROSS_SPLIT_CASE_ID")
    need(not (set(dev["normalized_text"])&set(train["normalized_text"])),"CROSS_SPLIT_TEXT")
    need(not (set(dev["normalized_text"])&set(eval_["normalized_text"])) and not (set(train["normalized_text"])&set(eval_["normalized_text"])),"CROSS_EVAL_TEXT")
    need(not(set(dev["signatures"])&set(train["signatures"])),"CROSS_SPLIT_TOPOLOGY")
    need(dev["counts"]=={"supported":78,"unsupported":16} and train["counts"]=={"supported":282,"unsupported":48},"EXTRACTION_SPLIT_COUNTS")
    need(eval_["counts"]=={"supported":24,"unsupported":4},"SEMANTIC_LABEL_COUNTS")
    need(cross["training/answer_matrix.jsonl"]["counts"]=={"supported":128,"unsupported":0},"ANSWER_COUNTS")
    no_core_mutation(root)
    report["format_gate"]="PASS_7_OF_7_SCOPE_PINNED"
    report["normative_r007"]="REVIEW_7_OF_7_UNCHANGED"
    report["ci_cero_certification"]="HOLD"
    return report

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--worker",nargs=2,metavar=("FILE","SHA256"))
    args=parser.parse_args()
    try:
        if args.worker:
            res=pt_worker(*args.worker)
        else:
            need(args.root is not None and args.out is not None,"ARGS_MISSING")
            root=args.root.resolve()
            need(not args.out.resolve().is_relative_to(root),"OUTSIDE_CANDIDATE_OUTPUT_REQUIRED")
            res=verify(root,Path(__file__).resolve())
            args.out.parent.mkdir(parents=True,exist_ok=True)
            args.out.write_text(json.dumps(res,indent=2,sort_keys=True)+"\n")
        print(json.dumps(res,sort_keys=True))
        return 0
    except (FormatError,OSError,subprocess.SubprocessError,TimeoutError,KeyError,TypeError,UnicodeError,json.JSONDecodeError) as exc:
        print(json.dumps({"status":"HOLD_FORMAT_AWARE_FAIL_CLOSED","reason":type(exc).__name__+":"+str(exc)[:200]}))
        return 2
if __name__=="__main__":
    raise SystemExit(main())
