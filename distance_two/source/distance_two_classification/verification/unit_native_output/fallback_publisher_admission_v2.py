"""Explicit admission of the frozen serial or reviewed parallel fallback publisher."""
import hashlib,json,pathlib
H=pathlib.Path(__file__).resolve().parent;ROOT=H.parents[1]
ORIGINAL='verification/frontier30/fallback11/publish.py'
PARALLEL='verification/frontier30/fallback11/publish_parallel_v2.py'
PRECEDING='verification/frontier30/fallback11/parallel-publisher-source-manifest.json'
PRECEDING_SHA='21a5b392695c7c1735caee75e5fe1a912b697783b28b2e46dee33451f8bd783f'
ORIGINAL_SHA='d65b19e656285aef25010f2834fdfa099fdea1d911317cfc3923224cdaebe0b5'
REQUIRED={ORIGINAL,PARALLEL,'verification/frontier30/fallback11/anchor_resource.py',
          'verification/frontier30/fallback11/resolve.py','verification/unit_mid/output/algebra.py',
          'baseline/staged_production/process_control.py'}
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
def authenticate(fallback,manifest=None,manifest_sha256=None):
 need(sha(ROOT/ORIGINAL)==ORIGINAL_SHA,'Frozen original fallback publisher changed')
 if fallback['verifier_sha256']==ORIGINAL_SHA:
  need(manifest is None and manifest_sha256 is None,'Original publisher must use the original admission path')
  return dict(scheme='frozen-original-fallback-publisher-v1',publisher_sha256=ORIGINAL_SHA,
              admission_source_sha256=sha(pathlib.Path(__file__).resolve()))
 need(manifest is not None and manifest_sha256 is not None,'Parallel publisher requires explicit caller-pinned source authority')
 need(sha(manifest)==manifest_sha256,'Parallel publisher manifest differs from caller pin')
 release=json.loads(manifest.read_bytes());sources=release['source_sha256']
 need(release['preceding_parallel_manifest_sha256']==PRECEDING_SHA and sha(ROOT/PRECEDING)==PRECEDING_SHA,'Preserved preceding parallel release changed')
 need(release['schema']=='d2-unit11-parallel-fallback-publisher-source-v1'and set(sources)==REQUIRED
      and release['original_publisher_sha256']==sources[ORIGINAL]==ORIGINAL_SHA,'Unknown parallel publisher source closure')
 need(all(sha(ROOT/name)==digest for name,digest in sources.items()),'Reviewed parallel publisher source changed')
 need(fallback['verifier_sha256']==sources[PARALLEL]
      and fallback['original_verifier_sha256']==ORIGINAL_SHA
      and fallback['publisher_manifest_sha256']==manifest_sha256
      and fallback['source_sha256']==sources,'Fallback receipt does not bind the admitted parallel source')
 execution=fallback['parallel_execution']
 need(type(execution['workers'])is int and 1<=execution['workers']<=64
      and execution['anchor_memory_mib']>=1
      and execution['workers']*execution['anchor_memory_mib']<=execution['total_memory_mib']
      and execution['legacy_seconds']>0,'Invalid bounded parallel replay execution')
 need(type(execution['address_space_cap'])is bool and type(execution['resident_memory_monitor'])is bool
      and execution['address_space_cap']!=execution['resident_memory_monitor'],'Unrecognized graph memory enforcement')
 database=ROOT/fallback['per_ordinal_basis_database'];solver=database.parent/'resolved.json';pins=database.parent/'inputs.json'
 need(sha(database)==fallback['per_ordinal_basis_database_sha256']and sha(solver)==fallback['solver_receipt_sha256'],
      'Resolved physical/graph authority changed')
 resolved=json.loads(solver.read_bytes());input_pins=json.loads(pins.read_bytes())
 need(resolved['status']=='PASS'and resolved['inputs']==input_pins
      and execution['native_worker_sha256']==input_pins['original_canonical_worker'],
      'Independent graph replay does not bind the original resolved graph binary')
 return dict(scheme='explicit-reviewed-parallel-fallback-publisher-v2',publisher_sha256=sources[PARALLEL],
             source_manifest_path=str(manifest.resolve()),source_manifest_sha256=manifest_sha256,preceding_parallel_manifest_sha256=PRECEDING_SHA,
             source_sha256=sources,independent_legacy_worker_sha256=execution['native_worker_sha256'],
             admission_source_sha256=sha(pathlib.Path(__file__).resolve()))
