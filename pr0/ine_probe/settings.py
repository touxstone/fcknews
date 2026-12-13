"""Parámetros del prototipo PR 0.

Los topes numéricos son los del contrato de arranque v0 (ver contrato-de-arranque-v0.md).
Cambiarlos aquí sin cambiar el contrato es un error de proceso.
"""

BASE_URL = "https://servicios.ine.es/wstempus/js/ES/"

CONTRACT_VERSION = "0.1"
ADAPTER_VERSION = "0.1.0-pr0"

# Red y origen
MAX_REDIRECTS = 3
MAX_RETRIES = 2
TIMEOUT_S = 10.0
RETRY_BASE_S = 0.15  # base del backoff; en tests se inyecta un valor menor
MAX_BYTES = 5_000_000

# Consulta
MAX_SERIES_PER_QUERY = 50
MAX_ROWS = 50_000
CONCURRENCY = 4

# Caché (segundos)
CACHE_TTL_S = {
    "monthly": 86_400,
    "quarterly": 604_800,
    "annual": 2_592_000,
}

# Presupuesto de IA (contrato §1.3.6)
AI_MAX_INPUT_TOKENS = 3_000
AI_MAX_OUTPUT_TOKENS = 300
AI_MAX_CANDIDATES = 12
AI_DIGEST_MAX_TOKENS = 1_200
AI_MAX_CALLS = 2

# Precios de referencia USD por millón de tokens (2026-12)
PRICES_USD_PER_M = {
    "input": 0.30,
    "output": 1.20,
    "cached_input": 0.006,
}

USER_AGENT = "fcknews-pr0/0.1 (+https://example.invalid; prototipo de validacion)"
