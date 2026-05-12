"""
main.py — Orquestrador do pipeline quantitativo.

Entry point que executa o fluxo completo:
1. Aquisicao de dados (download ou cache)
2. Geracao de features e sinais
3. Backtest
4. Calculo de metricas
5. Output (terminal + CSV + plots)
"""

import os

# pyrefly: ignore [missing-import]
import matplotlib
matplotlib.use("Agg")  # Backend nao-interativo (salva PNG sem abrir janela)
# pyrefly: ignore [missing-import]
import matplotlib.pyplot as plt
import pandas as pd

import config
from data_acquisition import load_or_download
from feature_engineering import MACrossoverWithVolFilter
from backtest_engine import BacktestEngine
from metrics import calculate_metrics, print_metrics


def plot_equity_curve(history: pd.DataFrame, symbol: str, output_dir: str) -> str:
    """Gera e salva plot da curva de equity de um ativo."""
    fig, axes = plt.subplots(3, 1, figsize=(14, 10), sharex=True,
                             gridspec_kw={"height_ratios": [3, 1, 1]})
    fig.suptitle(f"Backtest — {symbol}", fontsize=14, fontweight="bold")

    timestamps = pd.to_datetime(history["timestamp"])

    # Equity curve
    axes[0].plot(timestamps, history["equity"], color="#2196F3", linewidth=1)
    axes[0].set_ylabel("Equity (USDT)")
    axes[0].axhline(y=config.INITIAL_CAPITAL, color="gray", linestyle="--",
                    alpha=0.5, label=f"Capital Inicial ({config.INITIAL_CAPITAL})")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    # Preco do ativo
    axes[1].plot(timestamps, history["close"], color="#FF9800", linewidth=0.8)
    axes[1].set_ylabel("Preco (USDT)")
    axes[1].grid(True, alpha=0.3)

    # Posicao
    axes[2].fill_between(timestamps, history["position"], 0,
                         where=history["position"] > 0, color="#4CAF50",
                         alpha=0.5, label="Long")
    axes[2].fill_between(timestamps, history["position"], 0,
                         where=history["position"] < 0, color="#F44336",
                         alpha=0.5, label="Short")
    axes[2].set_ylabel("Posicao")
    axes[2].set_ylim(-1.5, 1.5)
    axes[2].legend(loc="upper right")
    axes[2].grid(True, alpha=0.3)

    plt.tight_layout()
    filepath = os.path.join(output_dir, f"{symbol}_equity_curve.png")
    plt.savefig(filepath, dpi=150)
    plt.close()
    return filepath


def plot_all_equity_curves(all_results: dict, output_dir: str) -> str:
    """Gera plot comparativo das curvas de equity de todos os ativos."""
    fig, ax = plt.subplots(figsize=(14, 6))
    ax.set_title("Comparativo — Curvas de Equity (Normalizadas)", fontsize=14,
                 fontweight="bold")

    colors = ["#2196F3", "#FF9800", "#4CAF50"]
    for i, (symbol, result) in enumerate(all_results.items()):
        history = result.history
        timestamps = pd.to_datetime(history["timestamp"])
        # Normalizar equity para base 1 (facilita comparacao)
        normalized = history["equity"] / history["equity"].iloc[0]
        color = colors[i % len(colors)]
        ax.plot(timestamps, normalized, label=symbol, color=color, linewidth=1)

    ax.axhline(y=1.0, color="gray", linestyle="--", alpha=0.5)
    ax.set_ylabel("Equity (normalizada, base 1.0)")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    filepath = os.path.join(output_dir, "all_equity_curves.png")
    plt.savefig(filepath, dpi=150)
    plt.close()
    return filepath


def main():
    """Executa o pipeline completo para todos os ativos."""
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    # Inicializar componentes
    signal_generator = MACrossoverWithVolFilter()
    engine = BacktestEngine(
        initial_capital=config.INITIAL_CAPITAL,
        taker_fee=config.TAKER_FEE,
        slippage_bps=config.SLIPPAGE_BPS,
    )

    all_results = {}
    all_metrics = {}

    print("=" * 60)
    print("  PIPELINE QUANTITATIVO — Crypto Perps (Binance)")
    print("=" * 60)
    print(f"  Ativos: {', '.join(config.SYMBOLS)}")
    print(f"  Periodo: {config.START_DATE} ate hoje")
    print(f"  Intervalo: {config.INTERVAL}")
    print(f"  Capital Inicial: {config.INITIAL_CAPITAL} USDT")
    print(f"  Estrategia: MA Crossover (20/72) + Vol Z-Score Filter")
    print("=" * 60)

    # ── Pipeline por ativo ────────────────────────────────────────
    for symbol in config.SYMBOLS:
        # 1. Aquisicao de dados
        df = load_or_download(symbol)

        # 2. Geracao de sinais
        print(f"\n🔧 Gerando sinais para {symbol}...")
        signals = signal_generator.generate(df)
        n_long = (signals == 1).sum()
        n_short = (signals == -1).sum()
        n_flat = (signals == 0).sum()
        print(f"  Sinais: {n_long} long | {n_short} short | {n_flat} flat")

        # 3. Backtest
        print(f"\n⚙️  Rodando backtest para {symbol}...")
        result = engine.run(df, signals)
        all_results[symbol] = result

        # 4. Metricas
        m = calculate_metrics(result)
        all_metrics[symbol] = m
        print_metrics(symbol, m)

        # 5. Plot individual
        plot_path = plot_equity_curve(result.history, symbol, config.OUTPUT_DIR)
        print(f"\n  📈 Plot salvo: {plot_path}")

    # ── Consolidacao ──────────────────────────────────────────────
    print(f"\n\n{'=' * 60}")
    print("  RESUMO CONSOLIDADO")
    print(f"{'=' * 60}")

    # Tabela de metricas no terminal
    metrics_df = pd.DataFrame(all_metrics).T
    metrics_df.index.name = "Ativo"
    print(f"\n{metrics_df.to_string()}")

    # Salvar CSV
    csv_path = os.path.join(config.OUTPUT_DIR, "metrics_summary.csv")
    metrics_df.to_csv(csv_path)
    print(f"\n  📄 Metricas salvas em: {csv_path}")

    # Plot comparativo
    comp_path = plot_all_equity_curves(all_results, config.OUTPUT_DIR)
    print(f"  📈 Plot comparativo salvo: {comp_path}")

    print(f"\n{'=' * 60}")
    print("  Pipeline concluido com sucesso!")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    main()
