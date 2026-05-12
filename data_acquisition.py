"""
data_acquisition.py — Módulo de aquisição e tratamento de dados.

Baixa o histórico de candles (klines) da API pública da Binance Futures
(USDⓈ-M) com paginação automática, rate limiting e retry com backoff.
Armazena os dados em Parquet para cache local.
"""

import os
import time
from datetime import datetime

import pandas as pd
import requests

import config


def _date_to_ms(date_str: str) -> int:
    """Converte string 'YYYY-MM-DD' para timestamp em milissegundos."""
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return int(dt.timestamp() * 1000)


def fetch_klines(symbol: str, interval: str, start_ms: int, end_ms: int) -> list:
    """
    Busca candles da API da Binance Futures com paginação automática.

    Faz requests sequenciais de até KLINES_LIMIT candles cada,
    avançando o startTime com base no closeTime do último candle retornado.
    Implementa rate limiting (pausa entre requests) e retry com backoff
    exponencial em caso de HTTP 429/418.

    Args:
        symbol: Par de trading (ex: "BTCUSDT")
        interval: Intervalo do candle (ex: "1h")
        start_ms: Timestamp inicial em milissegundos
        end_ms: Timestamp final em milissegundos

    Returns:
        Lista de listas com os dados brutos dos candles.
    """
    url = f"{config.API_BASE_URL}/fapi/v1/klines"
    all_klines = []
    current_start = start_ms

    while current_start < end_ms:
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": current_start,
            "endTime": end_ms,
            "limit": config.KLINES_LIMIT,
        }

        # Retry com backoff exponencial
        for attempt in range(config.MAX_RETRIES):
            try:
                response = requests.get(url, params=params, timeout=30)

                # Rate limit ou ban temporário — aguardar e tentar novamente
                if response.status_code in (429, 418):
                    wait_time = (2 ** attempt) * 2  # 2s, 4s, 8s
                    print(f"  ⚠ Rate limit (HTTP {response.status_code}). "
                          f"Aguardando {wait_time}s...")
                    time.sleep(wait_time)
                    continue

                response.raise_for_status()
                data = response.json()
                break

            except requests.exceptions.RequestException as e:
                if attempt < config.MAX_RETRIES - 1:
                    wait_time = (2 ** attempt) * 2
                    print(f"  ⚠ Erro na request (tentativa {attempt + 1}): {e}. "
                          f"Retentando em {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    raise RuntimeError(
                        f"Falha após {config.MAX_RETRIES} tentativas para "
                        f"{symbol}: {e}"
                    )

        if not data:
            break

        all_klines.extend(data)

        # Avança startTime para após o closeTime do último candle recebido
        last_close_time = data[-1][6]  # Índice 6 = close_time
        current_start = last_close_time + 1

        # Progresso
        n = len(all_klines)
        last_date = datetime.fromtimestamp(last_close_time / 1000).strftime("%Y-%m-%d")
        print(f"  → {n} candles baixados (até {last_date})")

        # Pausa entre requests para respeitar rate limits
        time.sleep(config.RATE_LIMIT_PAUSE)

    return all_klines


def _raw_to_dataframe(raw_klines: list) -> pd.DataFrame:
    """
    Converte a resposta bruta da API para um DataFrame limpo.

    Colunas mantidas: open_time, open, high, low, close, volume,
    close_time, quote_volume, trades.
    """
    columns = [
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades",
        "taker_buy_base_vol", "taker_buy_quote_vol", "ignore",
    ]

    df = pd.DataFrame(raw_klines, columns=columns)

    # Converter tipos
    float_cols = ["open", "high", "low", "close", "volume", "quote_volume"]
    for col in float_cols:
        df[col] = df[col].astype(float)

    df["trades"] = df["trades"].astype(int)

    # Converter timestamps para datetime
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms")

    # Remover colunas desnecessárias
    df = df.drop(columns=["taker_buy_base_vol", "taker_buy_quote_vol", "ignore"])

    # Remover duplicatas e ordenar
    df = df.drop_duplicates(subset="open_time").sort_values("open_time").reset_index(drop=True)

    return df


def download_symbol_data(symbol: str) -> pd.DataFrame:
    """
    Baixa todo o histórico de candles para um símbolo.

    Args:
        symbol: Par de trading (ex: "BTCUSDT")

    Returns:
        DataFrame com OHLCV limpo e ordenado.
    """
    print(f"\n📥 Baixando dados de {symbol} ({config.INTERVAL}) "
          f"desde {config.START_DATE}...")

    start_ms = _date_to_ms(config.START_DATE)
    end_ms = int(datetime.now().timestamp() * 1000)

    raw = fetch_klines(symbol, config.INTERVAL, start_ms, end_ms)
    df = _raw_to_dataframe(raw)

    print(f"  ✓ {len(df)} candles obtidos "
          f"({df['open_time'].iloc[0].date()} → {df['open_time'].iloc[-1].date()})")

    return df


def load_or_download(symbol: str, force: bool = False) -> pd.DataFrame:
    """
    Carrega dados do cache (Parquet) ou baixa da API se necessário.

    Args:
        symbol: Par de trading (ex: "BTCUSDT")
        force: Se True, ignora o cache e refaz o download.

    Returns:
        DataFrame com OHLCV limpo e ordenado.
    """
    os.makedirs(config.DATA_DIR, exist_ok=True)
    filepath = os.path.join(config.DATA_DIR, f"{symbol}_{config.INTERVAL}.parquet")

    if not force and os.path.exists(filepath):
        print(f"\n📂 Carregando {symbol} do cache ({filepath})")
        df = pd.read_parquet(filepath)
        print(f"  ✓ {len(df)} candles carregados "
              f"({df['open_time'].iloc[0].date()} → {df['open_time'].iloc[-1].date()})")
        return df

    # Baixar da API
    df = download_symbol_data(symbol)

    # Salvar em Parquet
    df.to_parquet(filepath, index=False)
    print(f"  💾 Dados salvos em {filepath}")

    return df
