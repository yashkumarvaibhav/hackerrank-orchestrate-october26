"""Full-agent defaults: cache replay, live providers, or an explicit loud fallback."""
from __future__ import annotations
from typing import TYPE_CHECKING

from pathlib import Path
from dataclasses import replace
import os
import sys
from .config import Config
from .providers import load_dotenv, ENDPOINTS, ProviderError

if TYPE_CHECKING:
    import argparse
    from .config import Config
    from .engine import AuditEngine


def add_live_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--no-alias-investigation",action="store_true",help="Ablate bounded gap retrieval")
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--live',dest='execution_mode',action='store_const',const='live',help='Require live-capable agent; use caches before calling providers')
    modes.add_argument('--cache-only',dest='execution_mode',action='store_const',const='cache',help='Replay full agent with no network; diagnose unavailable stages on a cache miss')
    modes.add_argument('--deterministic',dest='execution_mode',action='store_const',const='deterministic',help='Explicitly run the deterministic ablation')
    parser.set_defaults(execution_mode='auto')
    parser.add_argument('--llm-config',type=Path,help='Role settings; default code/llm_config.json')
    parser.add_argument('--run-id',default=os.getenv('AUDIT_RUN_ID','audit-agent'),help='Logical run/budget ID; reuse to resume')
    parser.add_argument('--token-cap',type=int,default=200000,help='Cumulative cap across resumes, including unknown failed attempts')


def credentials_present() -> bool:
    return any(os.getenv(name) for _,name in ENDPOINTS.values())


def live_config(args: argparse.Namespace, scope: str) -> Config:
    root=Config().root
    if args.execution_mode!='deterministic':load_dotenv(root/'.env')
    if args.token_cap<=0:raise ValueError('Token cap must be positive')
    settings=args.llm_config or root/'code/llm_config.json'
    if not settings.exists():settings=None
    cache=root/'.cache/audit/live'
    available=(cache.exists() and any(cache.glob('*.json'))) or (root/'code/replay/responses.json').exists()
    live=args.execution_mode in {'live','cache'} or (args.execution_mode=='auto' and (credentials_present() or available))
    reason=''
    if not live:
        reason='explicit deterministic ablation' if args.execution_mode=='deterministic' else 'no provider keys or live cache'
        print('WARNING: DETERMINISTIC FALLBACK: '+reason,file=sys.stderr)
    return Config(alias_investigation=not args.no_alias_investigation,live=live,cache_only=args.execution_mode=='cache' or (live and not credentials_present()),llm_config=settings,
        run_id=args.run_id,run_scope=scope,token_cap=args.token_cap,execution_mode=args.execution_mode,runtime_fallback=reason)


def build_engine(config: Config) -> AuditEngine:
    from .engine import AuditEngine
    try:
        return AuditEngine(config)
    except ProviderError:
        if config.execution_mode=='auto' and not credentials_present():
            reason='live cache is incomplete and no provider keys exist'
            print('WARNING: DETERMINISTIC FALLBACK: '+reason,file=sys.stderr)
            return AuditEngine(replace(config,live=False,cache_only=False,runtime_fallback=reason))
        raise
