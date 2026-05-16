#!/usr/bin/env python3
"""
Entry point: python run.py [--port PORT] [--host HOST] [--data-dir PATH]

Env vars (overridden by CLI flags):
  JIUZHOU_PORT      default 8000
  JIUZHOU_HOST      default 127.0.0.1
  JIUZHOU_DATA_DIR  absolute path to dir with nodes.json / edges.json
"""
import argparse
import os

from dotenv import load_dotenv

load_dotenv()

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Jiuzhou 3D Graph API Server")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("JIUZHOU_PORT", 8000)),
        help="Port to listen on (default: 8000)",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("JIUZHOU_HOST", "127.0.0.1"),
        help="Host to bind (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--data-dir",
        default=os.environ.get("JIUZHOU_DATA_DIR", ""),
        help="Absolute path to directory containing nodes.json and edges.json",
    )
    args = parser.parse_args()

    if args.data_dir:
        os.environ["JIUZHOU_DATA_DIR"] = args.data_dir

    uvicorn.run("api.main:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
