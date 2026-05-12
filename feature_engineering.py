"""
feature_engineering.py — Módulo de geração de features e sinais de trading.

Implementa uma interface modular (ABC) que permite trocar a estratégia
facilmente. A estratégia padrão combina cruzamento de médias móveis
(trend-following) com um filtro de z-score de volatilidade.
"""

from abc import ABC, abstractmethod

# pyrefly: ignore [missing-import]
import numpy as np
import pandas as pd


class SignalGenerator(ABC):
    """
    Interface base para geradores de sinal.

    Qualquer nova estratégia deve herdar desta classe e implementar
    o método `generate`, retornando uma Series com sinais:
      +1 = long, -1 = short, 0 = sem posição (flat)
    """

    @abstractmethod
    def generate(self, df: pd.DataFrame) -> pd.Series:
        """
        Gera sinais de trading a partir dos dados OHLCV.

        Args:
            df: DataFrame com colunas OHLCV (deve conter 'close').

        Returns:
            pd.Series com sinais: +1 (long), -1 (short), 0 (flat).
        """
        pass


class MACrossoverWithVolFilter(SignalGenerator):
    """
    Estratégia: Cruzamento de Médias Móveis + Filtro de Volatilidade.

    Sinal principal (trend-following):
        - SMA rápida cruza acima da SMA lenta → long (+1)
        - SMA rápida cruza abaixo da SMA lenta → short (-1)

    Filtro (mean-reversion):
        - Calcula z-score da volatilidade realizada
        - Quando z-score > threshold → neutraliza o sinal (flat)
        - Objetivo: evitar operar em regimes de volatilidade extrema,
          onde trend-following tende a sofrer whipsaws

    Parâmetros:
        fast_period: Janela da SMA rápida (padrão: 20 ≈ 20h)
        sortino = 0.0

    # Metricas de trades
    n_trades = len(trades)
    if n_trades > 0:
        slow_period: Janela da SMA lenta (padrão: 72 ≈ 3 dias)
        vol_window: Janela para volatilidade realizada (padrão: 24 ≈ 1 dia)
        zscore_window: Janela para média/std do z-score (padrão: 168 ≈ 1 semana)
        zscore_threshold: Limiar do z-score para neutralizar (padrão: 2.0)
    """

    def __init__(
        self,
        fast_period: int = 20,
        slow_period: int = 72,
        vol_window: int = 24,
        zscore_window: int = 168,
        zscore_threshold: float = 2.0,
    ):
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.vol_window = vol_window
        self.zscore_window = zscore_window
        self.zscore_threshold = zscore_threshold

    def generate(self, df: pd.DataFrame) -> pd.Series:
        """
        Gera sinais combinando MA crossover + filtro de volatilidade.

        Args:
            df: DataFrame com coluna 'close'.

        Returns:
            pd.Series com sinais: +1, -1 ou 0.
        """
        close = df["close"]

        # ── Feature 1: Cruzamento de Médias Móveis ─────────────────
        sma_fast = close.rolling(window=self.fast_period).mean()
        sma_slow = close.rolling(window=self.slow_period).mean()

        # +1 quando SMA rápida > SMA lenta, -1 quando SMA rápida < SMA lenta
        ma_signal = pd.Series(0, index=df.index)
        ma_signal[sma_fast > sma_slow] = 1
        ma_signal[sma_fast < sma_slow] = -1

        # ── Feature 2: Z-Score de Volatilidade ─────────────────────
        # Retornos logarítmicos
        log_returns = np.log(close / close.shift(1))

        # Volatilidade realizada (desvio padrão dos retornos em janela)
        realized_vol = log_returns.rolling(window=self.vol_window).std()

        # Z-score da volatilidade
        vol_mean = realized_vol.rolling(window=self.zscore_window).mean()
        vol_std = realized_vol.rolling(window=self.zscore_window).std()
        vol_zscore = (realized_vol - vol_mean) / vol_std

        # ── Sinal Composto ─────────────────────────────────────────
        # Neutralizar sinal quando volatilidade está em regime extremo
        signal = ma_signal.copy()
        signal[vol_zscore.abs() >= self.zscore_threshold] = 0

        # Preencher NaN do período de warm-up com 0 (sem posição)
        signal = signal.fillna(0).astype(int)

        return signal
