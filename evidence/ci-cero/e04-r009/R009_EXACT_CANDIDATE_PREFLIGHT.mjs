/* RIO E04 R009 negative preflight: structural only, never signs/authorizes/publication. */
function precheck(p){
 const h=[],validSha40=s=>typeof s==="string"&&/^[a-f0-9]{40}$/.test(s),validSha64=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s);
 const old="da61765487ecafb192411ff42cb00475e65fc260",repo="ivaniaworkshop-commits/rio-evidence-engine",rid=1440005158;
 if(!p||!p.freeze){h.push("FREEZE_RECEIPT_NOT_RETRIEVED");}
 if(!p?.freeze?.candidate_sha||!validSha40(p.freeze.candidate_sha))h.push("CANDIDATE_SHA_UNKNOWN");
 else if(p.freeze.candidate_sha===old)h.push("HISTORICAL_CANDIDATE_REJECTED");
 if(p?.freeze?.repository!==repo||p?.freeze?.repository_id!==rid)h.push("FREEZE_REPOSITORY_SCOPE_MISMATCH");
 if(p?.git?.repository!==repo||p?.git?.repository_id!==rid)h.push("GIT_REPOSITORY_SCOPE_MISMATCH");
 if(!validSha40(p?.git?.commit_sha)||p.git.commit_sha!==p?.freeze?.candidate_sha)h.push("GIT_COMMIT_FREEZE_SHA_MISMATCH");
 if(!validSha40(p?.git?.tree_sha)||p.git.tree_sha!==p?.freeze?.tree_sha)h.push("TREE_FREEZE_SHA_MISMATCH");
 if(!validSha64(p?.git?.manifest_sha256)||p.git.manifest_sha256!==p?.freeze?.manifest_sha256)h.push("MANIFEST_FREEZE_SHA_MISMATCH");
 if(!validSha64(p?.git?.delta_sha256)||p.git.delta_sha256!==p?.freeze?.delta_sha256)h.push("DELTA_FREEZE_SHA_MISMATCH");
 if(!validSha64(p?.freeze?.policy_sha256))h.push("POLICY_SHA_MISSING");
 if(p?.git?.verified_parser_patch_sha256!=="3ff88ba17f0b8f229b7682495f91070ee903315bcfd25e8d675861bb50cd0cd3")h.push("R008_EXACT_PATCH_NOT_VERIFIED");
 if(!validSha64(p?.freeze?.freeze_receipt_sha256)||p.freeze.signature_verification!=="INDEPENDENTLY_VERIFIED")h.push("FREEZE_SIGNATURE_UNVERIFIED");
 if(!validSha40(p?.runner?.runner_software_sha)||p.runner.runner_software_sha===p?.freeze?.candidate_sha)h.push("RUNNER_SOFTWARE_SHA_UNRESOLVED_OR_CONFLATED");
 if(p?.runner?.cryptographic_identity!=="INDEPENDENTLY_VERIFIED")h.push("RUNNER_CRYPTO_IDENTITY_UNVERIFIED");
 if(p?.results?.candidate_sha!==p?.freeze?.candidate_sha||p?.results?.runner_software_sha!==p?.runner?.runner_software_sha)h.push("RESULTS_PROVENANCE_SHA_MISMATCH");
 for(const v of ["312","314"]){const x=p?.results?.py?.[v];if(!x||x.failed!==0||x.skipped!==0||x.passed<1||x.source!=="FRESH_CANDIDATE_SHA")h.push("PY"+v+"_FRESH_STRICT_GATE_NOT_PASSED");}
 if(p?.compatibility?.requires_py310===true&&!p?.results?.py?.["310"]?.passed)h.push("PY310_COMPATIBILITY_REQUIRED_UNCOVERED");
 if(p?.compatibility?.requires_py311===true&&!p?.results?.py?.["311"]?.passed)h.push("PY311_COMPATIBILITY_REQUIRED_UNCOVERED");
 if(p?.results?.h00!=="PASS"||p?.results?.r007_unresolved_reviews!==0)h.push("H00_OR_R007_REVIEW_UNRESOLVED");
 if(p?.results?.h08!=="PASS_INDEPENDENT_EXTERNAL")h.push("H08_INDEPENDENT_HOLDOUT_NOT_VERIFIED");
 if(p?.results?.historical_receipts_used!==0||p?.results?.fresh_log_attestation!=="INDEPENDENTLY_VERIFIED")h.push("HISTORICAL_RESULTS_OR_UNVERIFIED_FRESHNESS");
 if(p?.results?.receipt_signature!=="INDEPENDENTLY_VERIFIED")h.push("RESULT_RECEIPT_SIGNATURE_UNVERIFIED");
 if(p?.git?.provider_http_status===200&&h.length>0)h.push("HTTP_200_NOT_A_CERTIFICATION");
 return {state:h.length?"HOLD":"READY_FOR_INDEPENDENT_CRYPTO_AND_AUTHORITY_VERIFICATION_ONLY",blockers:[...new Set(h)],certified:false};
}
export {precheck};
