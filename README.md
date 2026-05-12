# Pipeline Quantitativo Base — Crypto Perps (Binance)

Pipeline de pesquisa quantitativa para contratos perpétuos da Binance: aquisição de dados, sinal de trading, backtest e métricas de performance.

---

## Como Rodar

### Pré-requisitos

- Python 3.10+
- Conexão com a internet (para o primeiro download dos dados)

### Instalação e Execução

```bash
# 1. Criar ambiente virtual
python -m venv venv

# 2. Ativar o ambiente virtual
source venv/bin/activate        # bash/zsh
source venv/bin/activate.fish   # fish

# 3. Instalar dependências
pip install -r requirements.txt

# 4. Executar o pipeline completo
python main.py
```

Na primeira execução, os dados são baixados da API da Binance e salvos em cache local (`data/`). Execuções subsequentes usam o cache automaticamente.

### Output Gerado

```
output/
├── metrics_summary.csv         # Tabela com métricas por ativo
├── BTCUSDT_equity_curve.png    # Curva de equity do BTC
├── ETHUSDT_equity_curve.png    # Curva de equity do ETH
├── SOLUSDT_equity_curve.png    # Curva de equity do SOL
└── all_equity_curves.png       # Comparativo normalizado
```

Além dos arquivos, as métricas são exibidas diretamente no terminal.

---

## Estrutura do Projeto

```
pipeline-quant/
├── config.py                  # Configurações centralizadas
├── data_acquisition.py        # Módulo 1: Download e cache dos dados
├── feature_engineering.py     # Módulo 2: Geração de features/sinais
├── backtest_engine.py         # Módulo 3: Motor de backtest
├── metrics.py                 # Módulo 4: Cálculo de métricas
├── main.py                    # Módulo 5: Orquestrador (entry point)
├── requirements.txt           # Dependências
├── data/                      # Cache local dos dados (Parquet)
└── output/                    # CSVs e plots gerados
```

---

## Decisões Técnicas

### Linguagem e Dependências

**Python 3.10+** foi escolhido por eu ter maior facilidade em utilizar. As dependências foram mantidas no mínimo necessário:

- `requests` — chamadas HTTP à API da Binance
- `pandas` / `numpy` — manipulação e cálculos numéricos
- `matplotlib` — visualização dos resultados
- `pyarrow` — serialização eficiente em Parquet

Não foram utilizados frameworks de backtest prontos (Backtesting.py, Zipline) — o motor foi implementado do zero para demonstrar a capacidade de modelagem.

### Escolha dos Ativos

| Ativo | Justificativa |
|---|---|
| BTCUSDT | Perp mais líquido da Binance, dados desde 2019 |
| ETHUSDT | Segundo mais líquido, dados desde 2019 |
| SOLUSDT | Top 3 em volume de futuros, dados desde 2020 |

### Timeframe (1h)

Candles de 1 hora foram escolhidos como equilíbrio entre granularidade e volume de dados. Para 3+ anos, temos ~26.000 candles por ativo — suficiente para uma análise estatisticamente relevante. Candles diários dariam apenas ~1.100 pontos, insuficiente para avaliar a estratégia com confiança.

### Estratégia de Sinal

**Cruzamento de Médias Móveis (SMA 20/72) + Filtro de Z-Score de Volatilidade.**

A estratégia combina dois componentes:

1. **Trend-Following (MA Crossover)**: SMA rápida (20 períodos ≈ 20h) vs. SMA lenta (72 períodos ≈ 3 dias). Quando a rápida cruza acima da lenta → Long; quando cruza abaixo → Short.

2. **Filtro de Volatilidade (Z-Score)**: Calcula a volatilidade realizada (desvio padrão dos retornos log) em janela de 24h e compara com sua média/desvio em 168h (1 semana). Quando o z-score da volatilidade ultrapassa ±2.0 (regime extremo), o sinal é neutralizado (posição flat).

**Por quê?** O cruzamento de médias é um dos sinais mais utilizados e didáticos e também é simples de entender e implementar. O filtro de volatilidade adiciona um componente de risk management que evita operar em regimes de volatilidade extrema, onde estratégias de trend-following tendem a sofrer whipsaws (sinais falsos).

### Modelo de Backtest

- **Execução**: O sinal no candle `t` gera execução no close do candle `t`
- **Alocação**: 100% do capital por posição (sem alavancagem, 1x)
- **Posições**: Long (+1), Short (-1) ou Flat (0)
- **Custos**: Taker fee (0.05%) + Slippage (1 bps) cobrados a cada mudança de posição

### Custos Transacionais

| Componente | Valor | Fonte |
|---|---|---|
| Taker Fee | 0.05% | Binance Futures VIP 0 |
| Maker Fee | 0.02% | Binance Futures VIP 0 (não utilizada neste modelo) |
| Slippage | 1 bps | Estimativa conservadora para ativos de alta liquidez |

A taxa maker não é utilizada pois o modelo assume execução por ordens a mercado (market orders), que pagam taker fee.

### Armazenamento de Dados

Dados são salvos em formato **Parquet** (via pyarrow). Parquet é um formato colunar binário que oferece compressão eficiente e leitura rápida. É um formato muito utilizado em séries temporais financeiras. Na segunda execução, o pipeline carrega do cache sem refazer requests à API.

---

## Métricas de Output

| Métrica | Descrição |
|---|---|
| Retorno Acumulado (%) | Retorno total do período |
| Retorno Anualizado (%) | Retorno projetado para 1 ano |
| Max Drawdown (%) | Maior queda do pico ao vale da curva de equity |
| Sharpe Ratio | Retorno ajustado ao risco (anualizado, risk-free = 0) |
| Sortino Ratio | Como o Sharpe, mas penaliza apenas volatilidade negativa |
| Win Rate (%) | Percentual de trades com PnL positivo |
| Profit Factor | Razão entre lucros brutos e perdas brutas |
| Total de Trades | Quantidade de operações executadas |
| Custos Totais (USDT) | Total gasto em taxas + slippage |
| Capital Final (USDT) | Valor final da conta após o backtest |

---

## Modularidade

O projeto foi desenhado para ser facilmente extensível:

- **Trocar a estratégia**: Basta criar uma nova classe que herde de `SignalGenerator` (em `feature_engineering.py`) e implementar o método `generate()`. Depois, instanciar essa classe no `main.py` em vez da `MACrossoverWithVolFilter`.

- **Trocar a fonte de dados**: Modificar apenas `data_acquisition.py` para buscar dados de outra exchange ou fonte. A interface (`load_or_download`) permanece a mesma.

- **Adicionar métricas**: Inserir novos cálculos no dicionário retornado por `calculate_metrics()` em `metrics.py`.

---

## Limitações Conhecidas

- **Sem funding rate**: Contratos perpétuos cobram funding rate periodicamente. Este custo não está modelado.
- **Sem alavancagem**: O backtest opera com 1x. Em produção, futuros permitem alavancagem que impactaria o PnL e o risco.
- **Sem liquidação**: Não há simulação de margem/liquidação forçada.
- **Execução no close**: Na prática, a execução ocorre com slippage variável e latência. O modelo simplifica para close do candle + slippage fixo.
- **Sem order book**: O modelo assume liquidez infinita ao preço de close, o que é razoável para os ativos escolhidos (alta liquidez) mas não seria para altcoins de menor capitalização.
