"""Reproduce the controlled Gemini request comparison without printing credentials.

python3 code/evaluation/probe_media.py --file-id evidence_32 --ignore-cooldown
Successful requests reuse the ordinary cache; failed variants make at most one attempt.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import base64
import json
import struct
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit.config import Config
from audit.loaders import load_inputs,evidence_path
from audit.providers import ProviderClient,ProviderError,load_dotenv


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file-id',default='evidence_32')
    parser.add_argument('--run-id',default='audit-agent')
    parser.add_argument('--token-cap',type=int,default=200000)
    parser.add_argument('--timeout',type=float,default=30)
    parser.add_argument('--ignore-cooldown',action='store_true',help='Explicitly test each variant despite prior transient failure')
    args=parser.parse_args()
    config=Config(live=True,run_id=args.run_id,run_scope='media-diagnostic',token_cap=args.token_cap)
    load_dotenv(config.root/'.env')
    row=next((r for r in load_inputs(config.dataset)['evidence_files'] if r['file_id']==args.file_id),None)
    if not row:raise SystemExit('Unknown participant file ID')
    path=evidence_path(config.dataset,row['file_path'])
    if path.suffix!='.png':raise SystemExit('Choose a PNG for the image comparison')
    raw=path.read_bytes();width,height=struct.unpack('>II',raw[16:24])
    image=[{'role':'user','content':[{'type':'text','text':'Read this image. Return JSON with the exact email addresses and resource IDs visible. No prose.'},
        {'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(raw).decode()}}]}]
    plain=[{'role':'user','content':'Return JSON {"ok":true}.'}]
    common={'response_format':None,'reasoning_effort':None,'temperature':1,'timeout_seconds':args.timeout}
    variants=[('text_only_3_8','gemini-3.8-flash',plain,common),
        ('minimal_no_json_mode','gemini-3.8-flash',image,common),
        ('minimal_flash_lite','gemini-3.1-flash-lite',image,common),
        ('flash_lite_original_options','gemini-3.1-flash-lite',image,{**common,'response_format':{'type':'json_object'},'reasoning_effort':'low','temperature':0}),
        ('native_3_8_vision','gemini-3.8-flash',image,{**common,'api_style':'gemini_native'})]
    client=ProviderClient(config);client.retries=0;results=[]
    for name,model,messages,options in variants:
        client.roles['media']=['gemini:'+model]
        if args.ignore_cooldown:client.cooldowns={}
        start=time.monotonic()
        try:
            response=client.complete('media',messages,max_tokens=900,request_options=options)
            event=client.events[-1]
            result={'variant':name,'status':'success','seconds':round(time.monotonic()-start,2),'cache_hit':event['cache_hit'],
                'usage':response.get('usage'),'content':response['choices'][0]['message'].get('content')}
        except ProviderError as error:
            result={'variant':name,'status':str(error),'seconds':round(time.monotonic()-start,2),'cache_hit':False}
        result.update(image_bytes=len(raw),width=width,height=height,timeout=args.timeout)
        results.append(result)
        print(json.dumps({k:v for k,v in result.items() if k!='content'}))
    (config.root/'code/evaluation/request_comparison.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':main()
