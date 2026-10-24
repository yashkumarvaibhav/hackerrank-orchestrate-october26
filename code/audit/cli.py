"""Shared live-run switches. Importing modules never reads secrets or calls a network."""
from pathlib import Path
from .config import Config
from .providers import load_dotenv


def add_live_arguments(parser):
    parser.add_argument('--live', action='store_true', help='Use real providers and validated semantic intake')
    parser.add_argument('--cache-only', action='store_true', help='Replay live caches; fail if any required request is missing')
    parser.add_argument('--llm-config', type=Path, help='JSON with roles, rate limits and paid-equivalent prices')
    parser.add_argument('--run-id', default='llm-final', help='Persistent logical run/budget id; reuse to resume')
    parser.add_argument('--token-cap', type=int, default=200000, help='Cumulative cap across resumes, including unknown failed attempts')


def live_config(args, scope):
    root = Config().root
    if args.live or args.cache_only:
        load_dotenv(root / '.env')
    if args.token_cap <= 0:
        raise ValueError('Token cap must be positive')
    return Config(live=args.live or args.cache_only,cache_only=args.cache_only,llm_config=args.llm_config,
                  run_id=args.run_id,run_scope=scope,token_cap=args.token_cap)
