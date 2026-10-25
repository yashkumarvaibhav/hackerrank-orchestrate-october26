"""Evaluation-only gate: run the ordinary command in fresh, keyless copies."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.requests import canonical_json


def verify(root: Path, expected: Path, seeds: tuple[int, ...] = (17, 101)) -> list[dict]:
    expected_bytes=expected.read_bytes()
    manifest=json.loads((root/'code/replay/manifest.json').read_text())
    results=[]
    for seed in seeds:
        with tempfile.TemporaryDirectory(prefix='audit-replay-') as work:
            work=Path(work);clean=work/'clean repo';clean.mkdir()
            shutil.copytree(root/'code',clean/'code',ignore=shutil.ignore_patterns('__pycache__','*.pyc','full_run_diagnostics.json'))
            shutil.copytree(root/'dataset',clean/'dataset')
            guard=work/'guard';guard.mkdir()
            (guard/'sitecustomize.py').write_text('''import os,socket
from pathlib import Path
def denied(*args,**kwargs):
    with Path(os.environ['AUDIT_GATE_NETWORK_LOG']).open('a') as stream:stream.write('attempt\\n')
    raise RuntimeError('Network disabled by clean replay gate')
socket.create_connection=denied
socket.socket.connect=denied
''')
            env={k:v for k,v in os.environ.items() if not any(word in k for word in ('API_KEY','TOKEN','SECRET'))
                 and k not in {'AUDIT_RUN_ID','GROQ_MODEL','PYTHONPATH'}}
            # PATH holds only python3: no tesseract/pdftotext, so extracted text must come from the snapshot.
            tools=work/'bin';tools.mkdir();(tools/'python3').symlink_to(Path(sys.executable))
            env.update(PYTHONHASHSEED=str(seed),PYTHONPATH=str(guard),AUDIT_GATE_NETWORK_LOG=str(work/'network.log'),PATH=str(tools))
            assert not (clean/'.env').exists() and not (clean/'.cache').exists() and not (clean/'output.csv').exists()
            assert not (clean/'code/evaluation/full_run_diagnostics.json').exists()
            start=time.monotonic()
            process=subprocess.run(['python3','code/main.py'],cwd=clean,env=env,capture_output=True,timeout=600)
            actual=(clean/'output.csv').read_bytes() if (clean/'output.csv').exists() else b''
            summary=json.loads((clean/'code/evaluation/full_run.json').read_text())
            with (clean/'dataset/deletion_requests.csv').open(newline='') as stream:
                requested=[r['case_id'] for r in csv.DictReader(stream)]
            if actual:
                with (clean/'output.csv').open(newline='') as stream:order=[r['case_id'] for r in csv.DictReader(stream)]
            else:order=[]
            events=[json.loads(line) for line in (clean/'.cache/audit/runs/audit-agent/calls.jsonl').read_text().splitlines()]
            sequence=[e['logical_key'] for e in events if e.get('scope')=='full' and e.get('logical_key') and e['status'] in {'cached','success'}]
            same_requests=hashlib.sha256(canonical_json(sequence).encode()).hexdigest()==manifest['successful_request_sequence_sha256']
            result={'command':'python3 code/main.py','hash_seed':seed,'exit_code':process.returncode,
                    'no_env_file':True,'path_only_python3':True,'no_initial_runtime_cache':True,'no_initial_output':True,'no_prior_case_diagnostics':True,
                    'network_attempts':len((work/'network.log').read_text().splitlines()) if (work/'network.log').exists() else 0,
                    'same_successful_request_sequence':same_requests,'replayed_responses':len(sequence),
                    'fresh_model_calls':summary['usage']['live_calls'],'degraded_cases':len(summary.get('degraded_cases',[])),
                    'row_order_matches_requests':order==requested,'rows':len(order),
                    'byte_identical':actual==expected_bytes,'sha256':hashlib.sha256(actual).hexdigest(),
                    'seconds':round(time.monotonic()-start,3)}
            results.append(result)
            if process.returncode or not same_requests or not result['byte_identical'] or result['network_attempts'] or result['degraded_cases'] or not result['row_order_matches_requests']:
                log=root/'.cache/repro-v2/gate-failure.log'
                log.parent.mkdir(parents=True,exist_ok=True)
                log.write_bytes(process.stdout+process.stderr)
                raise ValueError('Clean replay gate failed: '+json.dumps(result))
            print(json.dumps(result),flush=True)
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected',type=Path,default=Config().root/'output.csv')
    args=parser.parse_args()
    results=verify(Config().root,args.expected)
    destination=Config().root/'code/evaluation/reproducibility_gate.json'
    destination.write_text(json.dumps({'passed':True,'runs':results},indent=2)+'\n')
    print(destination.read_text())
