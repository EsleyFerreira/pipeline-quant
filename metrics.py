"""
metrics.py — Calculo de metricas de performance do backtest.
"""

# pyrefly: ignore [missing-import]
import numpy as np
import pandas as pd
from backtest_engine import BacktestResult


def calculate_metrics(result: BacktestResult) -> dict:
    """Calcula todas as metricas de performance."""
    history = result.history
    trades = result.trades
    equity = history["equity"].values
    initial = equity[0]
    final = equity[-1]
    n_candles = len(equity)

    # Retorno Acumulado
    total_return = (final / initial) - 1

    # Retorno Anualizado (8760 horas/ano)
    n_years = n_candles / 8760
    if n_years > 0 and (1 + total_return) > 0:
        annual_return = (1 + total_return) ** (1 / n_years) - 1
    else:
        annual_return = 0.0

    # Maximum Drawdown
    peak = np.maximum.accumulate(equity)
    drawdown = (peak - equity) / peak
    max_drawdown = np.max(drawdown)

    # Retornos da equity
    equity_returns = np.diff(equity) / equity[:-1]

    # Sharpe Ratio (anualizado, risk-free = 0)
    if len(equity_returns) > 1 and np.std(equity_returns) > 0:
        sharpe = (np.mean(equity_returns) / np.std(equity_returns)) * np.sqrt(8760)
    else:
        sharpe = 0.0

    # Sortino Ratio (apenas downside vol)
    downside = equity_returns[equity_returns < 0]
    if len(downside) > 1 and np.std(downside) > 0:
        sortino = (np.mean(equity_returns) / np.std(downside)) * np.sqrt(8760)
    else:
        sortino = 0.0

    # Metricas de trades
    n_trades = len(trades)
    if n_trades > 0:
        trade_pnls = [t["pnl_pct"] for t in trades]
        winning = [p for p in trade_pnls if p > 0]
        losing = [p for p in trade_pnls if p <= 0]
        win_rate = len(winning) / n_trades
        total_gains = sum(winning) if winning else 0
        total_losses = abs(sum(losing)) if losing else 0
        profit_factor = total_gains / total_losses if total_losses > 0 else float("inf")
    else:
        win_rate = 0.0
        profit_factor = 0.0

    total_costs = history["costs"].sum()

    return {
        "Retorno Acumulado (%)": round(total_return * 100, 2),
        "Retorno Anualizado (%)": round(annual_return * 100, 2),
        "Max Drawdown (%)": round(max_drawdown * 100, 2),
        "Sharpe Ratio": round(sharpe, 3),
        "Sortino Ratio": round(sortino, 3),
        "Win Rate (%)": round(win_rate * 100, 2),
        "Profit Factor": round(profit_factor, 3),
        "Total de Trades": n_trades,
        "Custos Totais (USDT)": round(total_costs, 2),
        "Capital Final (USDT)": round(final, 2),
    }


def print_metrics(symbol: str, metrics: dict) -> None:
    """Exibe metricas formatadas no terminal."""
    print(f"\n{'=' * 50}")
    print(f"  Metricas — {symbol}")
    print(f"{'=' * 50}")
    for key, value in metrics.items():
        print(f"  {key:<28} {value:>12}")
    print(f"{'=' * 50}")
