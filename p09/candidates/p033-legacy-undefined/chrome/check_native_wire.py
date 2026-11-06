"""Validate generated synthetic wire against unchanged native schema; no Receiver/Maya/socket."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent;WORK=HERE.parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--native-source',type=Path,default=WORK/'p033-completion/native-retirement/mesh_scout_recovery.py')
parser.add_argument('--challenges',type=Path,default=HERE/'runtime/synthetic-native-challenges.json')
parser.add_argument('--cohort',type=Path,default=HERE.parent/'extension/recovery-machine-cohort.json')
parser.add_argument('--output',type=Path,default=HERE/'runtime/native-wire-result.json')
args=parser.parse_args()
SOURCE=args.native_source
EXPECTED='87cf9c42722afa9ce2cf9a5123172adcb2b0cd9c1848cffa0925036beca4fbb1'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==EXPECTED
spec=importlib.util.spec_from_file_location('owned_unchanged_retirement_validator',SOURCE)
native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
challenges=json.loads(args.challenges.read_text(encoding='utf-8'))
assert len(challenges)==2 and [c['phase'] for c in challenges]==['initial','final']
receiver_pins={'mesh_scout_maya.py':'300078c57468be8523e84c49ca85fa10035bb5c8d44b9f78d06df5bcc88b075c',
 'mesh_scout_receiver.py':'fa16f50998ffbef6545ecb405ab6b6f059ef8c2d15abbb72ffe9e1d35ce05b48',
 'mesh_scout_recovery.py':EXPECTED}
cohort_bytes=args.cohort.read_bytes();cohort_sha=hashlib.sha256(cohort_bytes).hexdigest()
assert json.loads(cohort_bytes)['receiverFiles']==receiver_pins
for c in challenges:
 assert set(c)==native.FIELDS|{'jobId'} and c['receiverPins']==receiver_pins and c['expires']-c['created']==15000 and c['candidateSHA']==cohort_sha
 assert native.validate_retirement_challenge(c,now=c['created']) is c
 try:native.validate_retirement_challenge({**c,'payloadRepresentation':'LEGACY_UNDEFINED'},now=c['created'])
 except ValueError as e:assert str(e)=='MACHINE_CHALLENGE_HOLD'
 else:raise AssertionError('EXTRA_FIELD_ACCEPTED')
record={'status':'PASS_UNCHANGED_NATIVE_WIRE_SCHEMA','native_source_SHA256':EXPECTED,'phases':2,
 'candidate_cohort_SHA256':cohort_sha,'candidate_cohort_bound':True,
 'exact_old_field_set':True,'receiver_pins_unchanged':True,'TTL_ms':15000,'extra_representation_wire_field_rejected':True,
 'grant_only_marker':True,'payload_bytes_verified':False,'native_witness_collection':False,'Receiver_instances':0,'Maya_calls':0,'network_calls':0,
 'limits':['Pure schema validation at the captured challenge creation time','Synthetic Chrome witnesses are not real native or owner-state attestations']}
out=args.output;assert not out.exists();out.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(json.dumps(record))
