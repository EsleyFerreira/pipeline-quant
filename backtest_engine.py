"""
backtest_engine.py — Motor de backtest para simulação de estratégias.

Itera candle a candle, gerencia posições (long/short/flat), calcula PnL
e aplica custos transacionais (taxas maker/taker + slippage).

Premissas:
    - Sinal no candle t → execução no close do candle t
    - Posição: 100% do capital alocado (sem alavancagem, 1x)
    - Custos cobrados a cada mudança de posição
    - Sem liquidação (posição nunca é forçada a fechar)
"""

from dataclasses import dataclass, field

# pyrefly: ignore [missing-import]
import numpy as np
import pandas as pd


@dataclass
class BacktestResult:
    """Resultado do backtest contendo a série temporal e log de trades."""
    # DataFrame com: timestamp, close, signal, position, equity, returns, costs, pnl
    history: pd.DataFrame
    # Lista de trades executados
    trades: list = field(default_factory=list)


class BacktestEngine:
    """
    Motor de backtest baseado em iteração candle a candle.

    Parâmetros:
        initial_capital: Capital inicial em USDT
        taker_fee: Taxa taker (cobrada em cada operação)
        slippage_bps: Slippage estimado em basis points
    """

    def __init__(
        self,
        initial_capital: float,
        taker_fee: float,
        slippage_bps: float,
    ):
        self.initial_capital = initial_capital
        self.taker_fee = taker_fee
        self.slippage_bps = slippage_bps

    def run(self, df: pd.DataFrame, signals: pd.Series) -> BacktestResult:
        """
        Executa o backtest sobre os dados com os sinais fornecidos.

        Lógica de PnL por candle:
            1. Retorno do ativo: r_t = (close_t / close_{t-1}) - 1
            2. PnL da posição: pnl_t = position_{t-1} * r_t * equity_{t-1}
            3. Custo (se houve mudança de posição):
               cost_t = |delta_pos| * close_t * (taker_fee + slippage)
            4. equity_t = equity_{t-1} + pnl_t - cost_t

        Args:
            df: DataFrame com OHLCV (deve conter 'close' e 'open_time').
            signals: Series com sinais (+1, -1, 0) alinhada ao DataFrame.

        Returns:
            BacktestResult com histórico e log de trades.
        """
        n = len(df)
        close_prices = df["close"].values
        timestamps = df["open_time"].values
        signal_values = signals.values

        # Arrays para resultados
        equity = np.zeros(n)
        positions = np.zeros(n)
        costs = np.zeros(n)
        pnl = np.zeros(n)
        returns = np.zeros(n)

        # Estado inicial
        equity[0] = self.initial_capital
        positions[0] = signal_values[0]

        # Custo da posição inicial (se não for flat)
        # Custo = fração do equity alocada * taxa (notional = equity * |posição|)
        if positions[0] != 0:
            costs[0] = (abs(positions[0]) * equity[0]
                        * (self.taker_fee + self.slippage_bps))
            equity[0] -= costs[0]

        # Log de trades
        trades = []
        current_trade = None

        # Iniciar trade se posição inicial != 0
        if positions[0] != 0:
            current_trade = {
                "entry_time": timestamps[0],
                "side": "LONG" if positions[0] > 0 else "SHORT",
                "entry_price": close_prices[0],
            }

        # ── Iteração candle a candle ──────────────────────────────
        for i in range(1, n):
            # Retorno do ativo
            r = (close_prices[i] / close_prices[i - 1]) - 1
            returns[i] = r

            # PnL da posição anterior
            pnl[i] = positions[i - 1] * r * equity[i - 1]

            # Nova posição baseada no sinal
            positions[i] = signal_values[i]

            # Custo de mudança de posição
            # Notional = equity atual * |delta_pos| (custo proporcional ao capital)
            delta_pos = abs(positions[i] - positions[i - 1])
            if delta_pos > 0:
                costs[i] = (delta_pos * equity[i - 1]
                            * (self.taker_fee + self.slippage_bps))

            # Atualizar equity
            equity[i] = equity[i - 1] + pnl[i] - costs[i]

            # Proteção: equity não pode ficar negativa (liquidação)
            if equity[i] <= 0:
                equity[i] = 0
                positions[i] = 0  # Forçar flat

            # ── Registro de trades ────────────────────────────────
            if positions[i] != positions[i - 1]:
                # Fechar trade anterior (se existia)
                if current_trade is not None:
                    current_trade["exit_time"] = timestamps[i]
                    current_trade["exit_price"] = close_prices[i]

                    # Calcular PnL do trade
                    if current_trade["side"] == "LONG":
                        trade_return = ((current_trade["exit_price"]
                                         / current_trade["entry_price"]) - 1)
                    else:
                        trade_return = ((current_trade["entry_price"]
                                         / current_trade["exit_price"]) - 1)

                    current_trade["pnl_pct"] = trade_return
                    trades.append(current_trade)

                # Abrir novo trade (se nova posição não é flat)
                if positions[i] != 0:
                    current_trade = {
                        "entry_time": timestamps[i],
                        "side": "LONG" if positions[i] > 0 else "SHORT",
                        "entry_price": close_prices[i],
                    }
                else:
                    current_trade = None

        # Fechar trade aberto no final (se houver)
        if current_trade is not None:
            current_trade["exit_time"] = timestamps[-1]
            current_trade["exit_price"] = close_prices[-1]
            if current_trade["side"] == "LONG":
                trade_return = ((current_trade["exit_price"]
                                 / current_trade["entry_price"]) - 1)
            else:
                trade_return = ((current_trade["entry_price"]
                                 / current_trade["exit_price"]) - 1)
            current_trade["pnl_pct"] = trade_return
            trades.append(current_trade)

        # ── Montar DataFrame de resultados ────────────────────────
        history = pd.DataFrame({
            "timestamp": timestamps,
            "close": close_prices,
            "signal": signal_values,
            "position": positions,
            "equity": equity,
            "returns": returns,
            "costs": costs,
            "pnl": pnl,
        })

        return BacktestResult(history=history, trades=trades)
