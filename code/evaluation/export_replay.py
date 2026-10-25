"""Bundle the actual semantic responses used by the final full pass and the public-sample scoring, never decisions."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.requests import canonical_json


def export(config: Config, destination: Path) -> dict:
    summary=json.loads((config.root/'code/evaluation/full_run.json').read_text())
    if summary.get('requests')!=518 or summary.get('usage',{}).get('run_id')!=config.run_id or summary.get('degraded_cases'):
        raise ValueError('Export requires a completed matching 518-case full run with zero degraded cases')
    ledger=config.cache_dir/'runs'/config.run_id/'calls.jsonl'
    lines=ledger.read_text().splitlines()
    marker=ledger.parent/'full_run_start.json'
    start=json.loads(marker.read_text())['lines'] if marker.exists() else 0
    events=[json.loads(line) for line in lines[start:]]
    full_keys={e['logical_key'] for e in events if e.get('scope')=='full' and e.get('logical_key')}
    # Sample-scope responses let the keyless evaluator reproduce the public-sample scores.
    sample_keys={e['logical_key'] for e in events if e.get('scope')=='sample' and e.get('logical_key')}
    keys=sorted(full_keys|sample_keys)
    if not keys:raise ValueError('No full-run semantic requests were recorded')
    records={}
    for key in keys:
        path=config.cache_dir/'requests'/(key+'.json')
        if not path.exists():raise ValueError('Full pass has an unresolved request: '+key)
        records[key]=json.loads(path.read_text())
    payload=canonical_json({'version':1,'requests':records}).encode()
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_bytes(payload)
    sequence=[e['logical_key'] for e in events if e.get('scope')=='full' and e.get('logical_key') and e['status'] in {'cached','success'}]
    manifest={'run_id':config.run_id,'scope':'full','requests':len(records),
              'full_scope_requests':len(full_keys),'sample_only_requests':len(sample_keys-full_keys),
              'successful_responses':len(sequence),
              'successful_request_sequence_sha256':hashlib.sha256(canonical_json(sequence).encode()).hexdigest(),
              'generation_failure_records':sum(r['kind']=='generation_failure' for r in records.values()),
              'bundle_sha256':hashlib.sha256(destination.read_bytes()).hexdigest(),
              'contents':'Actual model responses/control outcomes only; no final decisions or output rows.'}
    (destination.parent/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest


def export_extracted_text(config: Config, destination: Path) -> int:
    """Bundle local PDF/PNG text (default and psm6 OCR), keyed by file sha256 plus the cache suffix."""
    import csv
    texts={}
    with (config.dataset/'evidence_files.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            path=config.dataset/row['file_path']
            if path.suffix not in {'.pdf','.png'}:continue
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            primary=config.cache_dir/'extracted'/(digest+'.txt')
            if not primary.exists():raise ValueError('No extracted text cached for '+row['file_id'])
            texts[digest+'.txt']=primary.read_text()
            secondary=config.cache_dir/'extracted'/(digest+'.psm6.txt')
            if secondary.exists():texts[digest+'.psm6.txt']=secondary.read_text()
    destination.write_bytes(canonical_json(dict(sorted(texts.items()))).encode())
    return len(texts)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--destination',type=Path,default=Config().root/'code/replay/responses.json')
    args=parser.parse_args()
    config=Config(run_id=args.run_id)
    print(json.dumps(export(config,args.destination),indent=2))
    print('extracted text entries:',export_extracted_text(config,args.destination.parent/'extracted_text.json'))
