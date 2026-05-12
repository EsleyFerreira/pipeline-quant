"""
config.py — Configurações centralizadas do pipeline quantitativo.

Todas as constantes do projeto ficam aqui para facilitar ajustes
sem precisar mexer na lógica dos módulos.
"""

# ─── Ativos ───────────────────────────────────────────────────────────
# 3 contratos perpétuos USDⓈ-M com maior liquidez na Binance.
# BTCUSDT e ETHUSDT: dados disponíveis desde 2019.
# SOLUSDT: dados disponíveis desde 2020, top 3 em volume de futuros.
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]

# ─── Período e Granularidade ──────────────────────────────────────────
INTERVAL = "1h"          # Candles de 1 hora
START_DATE = "2022-01-01"  # Início do histórico (3+ anos)

# ─── API da Binance ───────────────────────────────────────────────────
API_BASE_URL = "https://fapi.binance.com"  # USDⓈ-M Futures (público, sem API key)
KLINES_LIMIT = 1500       # Máximo de candles por request (doc Binance)
RATE_LIMIT_PAUSE = 0.3    # Segundos de pausa entre requests
MAX_RETRIES = 3           # Tentativas em caso de erro HTTP

# ─── Custos Transacionais ─────────────────────────────────────────────
# Taxas padrão VIP 0 da Binance Futures (USDⓈ-M)
MAKER_FEE = 0.0002   # 0.02%
TAKER_FEE = 0.0005   # 0.05%
SLIPPAGE_BPS = 0.0001  # 1 basis point — estimativa conservadora

# ─── Backtest ─────────────────────────────────────────────────────────
INITIAL_CAPITAL = 10_000  # Capital inicial em USDT

# ─── Caminhos ─────────────────────────────────────────────────────────
DATA_DIR = "data"
OUTPUT_DIR = "output"
