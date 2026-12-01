"""Exemplo de agente consumidor chamando o Agente Analista de Planilhas via Google A2A (JSON-RPC 2.0)."""

from __future__ import annotations

import argparse
import json
import os
import sys

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description="Cliente A2A de exemplo para 02-agente-planilhas v2.0")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="URL base da API")
    parser.add_argument("--api-key", default=os.environ.get("SHEETS_API_KEY", ""), help="API Key do projeto")
    parser.add_argument("--question", required=True, help="Pergunta analítica")
    parser.add_argument("--urn", action="append", default=[], help="URN(s) de dataset (opcional; sem URN usa pgvector)")
    args = parser.parse_args()

    if not args.api_key:
        print("Informe --api-key ou defina SHEETS_API_KEY.", file=sys.stderr)
        return 2

    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=60.0) as client:
        # 1. Descoberta do Agent Card
        card = client.get("/.well-known/agent.json").json()
        print(f"Agente descoberto: {card['name']} v{card['version']} ({card['url']})")

        # 2. Envio de mensagem A2A (`message/send`)
        metadata = {"urns": args.urn} if args.urn else {}
        rpc = {
            "jsonrpc": "2.0",
            "id": "demo-1",
            "method": "message/send",
            "params": {
                "message": {
                    "role": "user",
                    "parts": [{"kind": "text", "text": args.question}],
                },
                "metadata": metadata,
            },
        }
        resp = client.post("/a2a", headers={"X-API-Key": args.api_key}, json=rpc)
        resp.raise_for_status()
        body = resp.json()
        print(json.dumps(body, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
