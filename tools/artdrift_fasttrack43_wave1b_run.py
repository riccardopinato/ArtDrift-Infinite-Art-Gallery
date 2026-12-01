#!/usr/bin/env python3
"""Actually execute pinned Factory 4.3 on 100 real Art Drift Walters source rows.

Runs cold/partial, SHA-checked checkpoint restore, actual completion, true
unchanged noop, one synthetic Italian text delta, cache-hit revert and GC
dry-run. All state under build/ and no app catalog/Flutter asset mutation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from artdrift_fasttrack43_wave1b_adapter import (
    BASE_ORIGIN_SHA, prepare, write_json,
)
from fasttrack4_activate import activate
from fasttrack4_checkpoint import pack, restore
from fasttrack4_cache_maintenance import compact


def execute(root: Path, art: Path, queue: Path, policy: Path, research: Path) -> dict:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    records, rights, provenance = prepare(
        art, queue, policy, research, source_commit=BASE_ORIGIN_SHA,
        variant="baseline")
    write_json(root / "consumer-provenance.json", provenance)
    write_json(root / "rights-hold-index.json", rights)
    write_json(root / "walters-normalized.json", records)

    source_revision = "artdrift-source-1c5d178-walters100-20261201"
    partial = activate(root / "source-state", records,
                       source_revision=source_revision, workers="auto",
                       batch_size=100, max_batches=2)
    write_json(root / "partial.json", partial)
    bundle = root / "portable-checkpoint.zip"
    packed = pack(root / "source-state", bundle,
                  namespace="artdrift-100walters-sourceonly-43")
    # Same-job witness checks transport integrity but is not an independent
    # cryptographic signature or cross-runner trust channel.
    witness = hashlib.sha256(bundle.read_bytes()).hexdigest()
    new_root = root / "restored-state"
    restored = restore(bundle, new_root,
                       namespace="artdrift-100walters-sourceonly-43",
                       expected_sha256=witness)
    resumed = activate(new_root, records, source_revision=source_revision,
                       workers="auto", batch_size=100)
    write_json(root / "resumed.json", resumed)
    unchanged = activate(new_root, records, source_revision=source_revision,
                         workers="auto")
    write_json(root / "unchanged.json", unchanged)

    original = json.loads(Path(art).read_text(encoding="utf-8"))
    from artdrift_fasttrack43_wave1b_adapter import walters_normalized
    demo = walters_normalized(original, source_commit=BASE_ORIGIN_SHA,
                             variant="one-italian-demo-edit")
    demo_delta = activate(new_root, demo,
                          source_revision=source_revision+"-synthetic-it",
                          workers="auto")
    write_json(root / "one-italian-demo.json", demo_delta)
    reverted = activate(new_root, records,
                        source_revision=source_revision+"-reverted",
                        workers="auto")
    write_json(root / "reverted.json", reverted)
    cache_dry_run = compact(new_root, max_bytes=256*1024*1024, apply=False)
    write_json(root / "cache-dry-run.json", cache_dry_run)
    passed = (
        len(records)==100
        and rights["candidateCount"]==52
        and rights["individualImagesCertified"]==rights["appArtworksPublished"]==0
        and all(r["admittedToRuntime"] is False for r in rights["records"])
        and partial["stage"]["compiled"]==200 and partial["pendingAfter"]==400
        and resumed["stage"]["compiled"]==400 and resumed["pendingAfter"]==0
        and resumed["localeSlots"]==600 and resumed["stagedArtifacts"]==600
        and unchanged["stage"]["compiled"]==unchanged["sourceEvents"]==0
        and demo_delta["changedLocaleSlots"]==demo_delta["stage"]["compiled"]==1
        and demo_delta["unchangedSourceSlots"]==599
        and reverted["changedLocaleSlots"]==reverted["stage"]["compiled"]==1
        and reverted["stage"]["qaCacheHits"]==1
        and reverted["stage"]["artifactCacheHits"]==1
        and reverted["stage"]["qaComputed"]==0
        and reverted["stage"]["artifactsComputed"]==0
        and all(r["sourceReconciliationPassed"] and not r["runtimePublished"]
                and not r["modelInferencePerformed"] and not r["domainQaCertified"]
                for r in (partial,resumed,unchanged,demo_delta,reverted))
        and not provenance["runtimePublished"]
    )
    report = {
        "schema":"artdrift.fasttrack43.wave1b.execution_receipt.v1",
        "sourceOnly":True,
        "realSourceRecords":len(records), "realSourceLocaleSlots":600,
        "sourceCandidatesRightsHeld":52,
        "factoryCoreCommit":provenance["factoryCoreCommit"],
        "initialCompiled":partial["stage"]["compiled"],
        "resumedCompiled":resumed["stage"]["compiled"],
        "unchangedCompiled":unchanged["stage"]["compiled"],
        "syntheticItalianChangedSlots":demo_delta["changedLocaleSlots"],
        "revertQaCacheHits":reverted["stage"]["qaCacheHits"],
        "revertArtifactCacheHits":reverted["stage"]["artifactCacheHits"],
        "checkpointSha256":witness,
        "checkpointBytes":bundle.stat().st_size,
        "checkpointPacker":packed,
        "checkpointRestorer":restored,
        "liveCacheMaintenanceApplied":False,
        "newArtworksImported":0, "newMuseumsImported":0,
        "modelInferencePerformed":False, "rightsAutomaticallyCertified":False,
        "runtimePublished":False, "pass":bool(passed),
    }
    write_json(root / "execution-receipt.json", report)
    print("ARTDRIFT_FT43_REAL_EXECUTION", json.dumps({
        "passed":report["pass"],"realRecords":100,"locales":600,
        "checkpointResume":[report["initialCompiled"],report["resumedCompiled"]],
        "unchanged":report["unchangedCompiled"],
        "changed":report["syntheticItalianChangedSlots"],
        "cacheHits":[report["revertQaCacheHits"],report["revertArtifactCacheHits"]],
        "rightsHolds":52,"imported":0,
    },sort_keys=True),flush=True)
    if not passed:
        raise ValueError("FASTTRACK43_CONSUMER_ACCEPTANCE_FAILED")
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--art-source",type=Path,required=True)
    parser.add_argument("--queue",type=Path,required=True)
    parser.add_argument("--policy",type=Path,required=True)
    parser.add_argument("--research",type=Path,required=True)
    args=parser.parse_args()
    execute(args.out,args.art_source,args.queue,args.policy,args.research)


if __name__=="__main__":
    main()
