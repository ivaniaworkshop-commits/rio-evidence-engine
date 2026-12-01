#!/usr/bin/env python3
"""R011 adversarial tests for fixed-input format checker. No 254-test rerun."""
import copy,hashlib,io,json,os,pathlib,pickle,random,subprocess,sys,tempfile,unittest,warnings,zipfile
from unittest import mock
sys.path.insert(0,str(pathlib.Path(os.environ.get("RIO_R011_CHECKER_DIR",str(pathlib.Path(__file__).resolve().parents[1]/"tools/ci")))))
import r011_format_aware_checker as c
ROOT=pathlib.Path(os.environ["RIO_R011_CANDIDATE_ROOT"]).resolve()
class GuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.semantic=(ROOT/"evaluation/semantic_fixture.jsonl").read_bytes()
        cls.answer=(ROOT/"training/answer_matrix.jsonl").read_bytes()
        cls.extraction=(ROOT/"training/extraction_dev.jsonl").read_bytes()
        cls.pt=(ROOT/"model/byte_gru.pt").read_bytes()
        cls.rows=[json.loads(x) for x in cls.extraction.splitlines()]
    def failed(self, fn, code):
        with self.assertRaises(c.FormatError) as ctx:fn()
        self.assertIn(code,str(ctx.exception))
    def encode(self,objs):
        return b"".join(json.dumps(o,ensure_ascii=False,sort_keys=True).encode()+b"\n" for o in objs)
    def test_01_pin_literal_scope(self):
        self.assertEqual(len(c.PINS),7)
        self.assertEqual(c.CANDIDATE,subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip())
    def test_02_manifest_wrong_hash(self):
        m=json.loads((ROOT/"MANIFEST.json").read_text());m["files"][0]["sha256"]="0"*64
        self.assertNotEqual(c.sha(json.dumps(m).encode()),c.MANIFEST_SHA256)
    def test_03_json_duplicate_top(self):
        raw=b'{"case_id":"TEXT-999","case_id":"TEXT-001"}\n'
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",raw),"JSON_DUPLICATE_KEY")
    def test_04_json_duplicate_nested(self):
        raw=b'{"case_id":"TEXT-999","family":"plain","text":"A","expected":{"tasks":[],"tasks":[]},"provenance":"AUTHORED_PUBLIC_NOT_REAL_USERS_NOT_TRAINING_DATA"}\n'
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",raw),"JSON_DUPLICATE_KEY")
    def test_05_invalid_utf8(self):
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",b'\xff\n'),"JSON_INVALID")
    def test_06_invalid_json(self):
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",b'{"case_id":\n'),"JSON_INVALID")
    def test_07_unknown_case_field(self):
        row=json.loads(self.semantic.splitlines()[0]);row["secret"]="x"
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row])),"JSONL_RECORD_SCHEMA")
    def test_08_newline_missing(self):
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.semantic[:-1]),"JSONL_BOUNDS_OR_NEWLINE")
    def test_09_crlf_denied(self):
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",b'{}\r\n'),"JSONL_BOUNDS_OR_NEWLINE")
    def test_10_big_line_denied(self):
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",b'"'+b"x"*9000+b'"\n'),"JSON_LINE_TOO_LARGE")
    def test_11_big_total_denied(self):
        self.failed(lambda:c.validate_jsonl_bytes("training/extraction_train.jsonl",b'{}\n'*100010),"JSONL_ROWS_BOUNDS")
    def test_12_json_nesting_denied(self):
        self.failed(lambda:c.decode_json(b'['*65+b'0'+b']'*65),"JSON_DEPTH")
    def test_13_nonfinite_denied(self):
        self.failed(lambda:c.decode_json(b'{"x": NaN}'),"JSON_NONFINITE")
    def test_14_wrong_provenance(self):
        row=json.loads(self.semantic.splitlines()[0]);row["provenance"]="EXTERNAL_EVALUATOR"
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row])),"SEMANTIC_PROVENANCE")
    def test_15_duplicate_case_id(self):
        row=json.loads(self.semantic.splitlines()[0])
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row,row])),"CASE_ID_DUPLICATE")
    def test_16_graph_cycle(self):
        row=json.loads(self.semantic.splitlines()[0])
        row["expected"]["tasks"][0]["depends_on"]=["D"]
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row])),"GRAPH_CYCLE")
    def test_17_graph_duplicate_id(self):
        row=json.loads(self.semantic.splitlines()[0])
        row["expected"]["tasks"][1]["id"]="A"
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row])),"TASK_DUPLICATE")
    def test_18_graph_unexpected_duration(self):
        row=json.loads(self.semantic.splitlines()[0]);row["expected"]["durations"]["Z"]=17
        self.failed(lambda:c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row])),"DURATION_COVERAGE")
    def test_19_extraction_target_tamper(self):
        row=copy.deepcopy(self.rows[0]);row["target"]='{"tasks":[],"durations":{}}'
        self.failed(lambda:c.validate_jsonl_bytes("training/extraction_dev.jsonl",self.encode([row])),"EXTRACTION_TARGET_REFERENCE_MISMATCH")
    def test_20_extraction_signature_mismatch(self):
        row=copy.deepcopy(self.rows[0]);row["graph_signature"]='[4,[]]'
        self.failed(lambda:c.validate_jsonl_bytes("training/extraction_dev.jsonl",self.encode([row])),"EXTRACTION_SIGNATURE_MISMATCH")
    def test_21_extraction_split_swap(self):
        row=copy.deepcopy(self.rows[0]);row["split"]="train"
        self.failed(lambda:c.validate_jsonl_bytes("training/extraction_dev.jsonl",self.encode([row])),"EXTRACTION_SPLIT")
    def test_22_extraction_kind_swap(self):
        row=copy.deepcopy(self.rows[0]);row["kind"]="unsupported"
        self.failed(lambda:c.validate_jsonl_bytes("training/extraction_dev.jsonl",self.encode([row])),"EXTRACTION_PROVENANCE")
    def test_23_answer_oracle_tamper(self):
        row=json.loads(self.answer.splitlines()[0]);row["reference"]["critical_path_minutes"]+=1
        self.failed(lambda:c.validate_jsonl_bytes("training/answer_matrix.jsonl",self.encode([row])),"ANSWER_ORACLE_MISMATCH")
    def test_24_answer_reference_provenance(self):
        row=json.loads(self.answer.splitlines()[0]);row["reference"]["scope"]="SIGNED_EXTERNAL"
        self.failed(lambda:c.validate_jsonl_bytes("training/answer_matrix.jsonl",self.encode([row])),"ANSWER_REFERENCE_PROVENANCE")
    def test_25_unknown_path(self):
        self.failed(lambda:c.validate_jsonl_bytes("training/secret.jsonl",b'{}\n'),"FILE_NOT_PINNED_JSONL")
    def test_26_pt_invalid_magic(self):
        self.failed(lambda:c.static_pt_bytes("model/byte_gru.pt",b'P'*150),"PT_FORMAT_OR_PICKLE_ERROR")
    def test_27_pt_wrong_zip_prefix(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:z.writestr("escape/data.pkl",b"hello")
        self.failed(lambda:c.static_pt_bytes("model/byte_gru.pt",b.getvalue()),"PT_MEMBER_ALLOWLIST")
    def test_28_pt_zip_duplicate_member(self):
        b=io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            with zipfile.ZipFile(b,"w") as z:
                z.writestr("byte_gru/data.pkl",b"foo")
                z.writestr("byte_gru/data.pkl",b"bar")
        self.failed(lambda:c.static_pt_bytes("model/byte_gru.pt",b.getvalue()),"PT_MEMBER_DUPLICATE_OR_LIMIT")
    def test_29_pt_unknown_global_pickle(self):
        data=pickle.dumps(eval,protocol=2)
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:z.writestr("byte_gru/data.pkl",data)
        self.failed(lambda:c.static_pt_bytes("model/byte_gru.pt",b.getvalue()),"PT_UNTRUSTED_GLOBAL")
    def test_30_pt_disallow_compression_bomb(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("byte_gru/data.pkl",b'Z'*200000)
        self.failed(lambda:c.static_pt_bytes("model/byte_gru.pt",b.getvalue()),"PT_ZIP_RATIO")
    def test_31_pt_shape_fabrication_rejected(self):
        import torch
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            p=pathlib.Path(d)/"byte_gru.pt"
            torch.save({"state_dict":{"evil":torch.ones(1)},"architecture":"embedding16_gru32_byte256_v1"},p)
            self.failed(lambda:c.pt_worker(p,c.sha(p.read_bytes())),"PT_STATE_KEYS")
    def test_32_pt_worker_digest_reject(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            p=pathlib.Path(d)/"byte_gru.pt";p.write_bytes(self.pt)
            self.failed(lambda:c.pt_worker(p,"0"*64),"PT_WORKER_DIGEST_MISMATCH")
    def test_33_untrusted_unexpected_entry(self):
        raw=self.pt; b=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as zin,zipfile.ZipFile(b,"w") as zout:
            for name in zin.namelist():zout.writestr(name,zin.read(name))
            zout.writestr("byte_gru/unknown.sh",b"echo injection")
        self.failed(lambda:c.static_pt_bytes("model/byte_gru.pt",b.getvalue()),"PT_MEMBER_ALLOWLIST")
    def test_34_fuzz_text_serialization(self):
        rng=random.Random(20261201)
        for i in range(100):
            row=copy.deepcopy(json.loads(self.semantic.splitlines()[0]))
            row["case_id"]="TEXT-999"
            row["text"]="".join(rng.choice('\u00f1\U0001f600[]{}\\\\"abc ') for _ in range(rng.randrange(1,200))).strip() or "A"
            with self.subTest(i=i):
                z=c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row]))
                self.assertEqual(z["rows"],1)
    def test_35_new_corpus_case_reuse_not_candidate(self):
        # A fresh authored graph outside the pinned candidate is a method-reuse fixture only.
        row={"case_id":"TEXT-999","family":"fresh_test_fixture","text":"Task Z takes 8 minutes, no prerequisites.",
             "expected":{"tasks":[{"id":"Z","depends_on":[]}],"durations":{"Z":8}},
             "provenance":"AUTHORED_PUBLIC_NOT_REAL_USERS_NOT_TRAINING_DATA"}
        self.assertEqual(c.validate_jsonl_bytes("evaluation/semantic_fixture.jsonl",self.encode([row]))["counts"]["supported"],1)
        self.assertNotEqual(c.sha(self.encode([row])),c.PINS["evaluation/semantic_fixture.jsonl"][0])
    def test_36_null_h08_not_certified(self):
        self.assertEqual(c.SCANNER_R007_SHA256,"e891dcb956da328ec6c4d1cbaaff78d576d1f835dd92abeb7fab40e9b3ef0b1a")
        self.assertEqual(c.VERSION,"RIO_E04_R011_FORMAT_AWARE/1.0")

    def test_37_every_file_substitution_denied_before_torch(self):
        import shutil
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            root=pathlib.Path(d)
            ix={p:{"bytes":size,"sha256":digest} for p,(digest,size,_) in c.PINS.items()}
            for name in c.PINS:
                f=root/name;f.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(ROOT/name,f)
            self.assertEqual(len(c.pin_inputs(root,ix)),7)
            for name in c.PINS:
                with self.subTest(name=name):
                    p=root/name;raw=p.read_bytes()
                    p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
                    self.failed(lambda:c.pin_inputs(root,ix),"PINNED_BYTES_MISMATCH")
                    p.write_bytes(raw)
    def test_38_symlink_denied(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            root=pathlib.Path(d);ix={}
            for name in c.PINS:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes((ROOT/name).read_bytes())
                ix[name]={"bytes":c.PINS[name][1],"sha256":c.PINS[name][0]}
            first=root/"model/byte_gru.pt";first.unlink();first.symlink_to(ROOT/"model/byte_gru.pt")
            self.failed(lambda:c.pin_inputs(root,ix),"FILE_PATH_BOUNDARY")
    def test_39_manifest_scope_substitution_denied(self):
        import shutil
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            root=pathlib.Path(d);ix={}
            for name in c.PINS:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,p)
                ix[name]={"bytes":c.PINS[name][1],"sha256":c.PINS[name][0]}
            ix["training/extraction_dev.jsonl"]["sha256"]="f"*64
            self.failed(lambda:c.pin_inputs(root,ix),"MANIFEST_SEVEN_ENTRY_MISMATCH")
    def _git_fake(self, sha=None,tree=None,dirty="",remote=None):
        vals=["" if sha is None else sha,"" if tree is None else tree,dirty,
              remote or "https://github.com/"+c.REPO+".git"]
        def run(*a,**k):
            from subprocess import CompletedProcess
            return CompletedProcess(a,0,vals.pop(0),"")
        return run
    def test_40_repository_origin_spoof_denied(self):
        with mock.patch.object(c.subprocess,"run",side_effect=self._git_fake(c.CANDIDATE,c.TREE,remote="https://evil.tld/"+c.REPO+".git")):
            self.failed(lambda:c.no_core_mutation(ROOT),"REPOSITORY_SCOPE_MISMATCH")
    def test_41_candidate_sha_swap_denied(self):
        with mock.patch.object(c.subprocess,"run",side_effect=self._git_fake("0"*40,c.TREE)):
            self.failed(lambda:c.no_core_mutation(ROOT),"CANDIDATE_SHA_MISMATCH")
    def test_42_candidate_tree_swap_denied(self):
        with mock.patch.object(c.subprocess,"run",side_effect=self._git_fake(c.CANDIDATE,"0"*40)):
            self.failed(lambda:c.no_core_mutation(ROOT),"CANDIDATE_TREE_MISMATCH")
    def test_43_dirty_repository_denied(self):
        with mock.patch.object(c.subprocess,"run",side_effect=self._git_fake(c.CANDIDATE,c.TREE,dirty=" M rio_evidence/core.py")):
            self.failed(lambda:c.no_core_mutation(ROOT),"CANDIDATE_DIRTY")
    def test_44_checker_does_not_sign_or_promote(self):
        j=json.loads(pathlib.Path(os.environ["RIO_R011_REPORT_PATH"]).read_text())
        self.assertEqual(j["format_gate"],"PASS_7_OF_7_SCOPE_PINNED")
        self.assertEqual(j["normative_r007"],"REVIEW_7_OF_7_UNCHANGED")
        self.assertEqual(j["ci_cero_certification"],"HOLD")
        self.assertEqual(j["signed_authority"],"NOT_PROVIDED")

if __name__=="__main__":unittest.main(verbosity=2)
