# MarketMind
### An Adaptive Adversarial Market-Making Agent

Market making is not just about placing buy and sell orders. A market maker also needs to manage inventory, respond to changing market conditions, and avoid trading against participants who may have better information.

I developed MarketMind to explore these challenges through a simulated trading environment. The goal is to build a market-making agent that can adjust its quotes according to market activity while keeping risk under control.

The project combines a simulated exchange, adaptive pricing strategies, risk management, execution tracking, and performance benchmarking.

## Key Features

- Simulates a financial market using a limit order book with price-time priority.
- Generates buy and sell quotes using an adaptive pricing strategy.
- Adjusts quotes based on inventory and market conditions.
- Detects potentially toxic order flow using volatility and order-book and trade imbalance.
- Applies risk checks for inventory, order size, cash balance, and exposure.
- Tracks executed trades, transaction fees, cash, and inventory.
- Simulates different market participants, including random, momentum-based, and informed traders.
- Compares multiple market-making strategies across different market scenarios.
- Includes an interactive Streamlit dashboard for running simulations and viewing results.

## Market-Making Strategies

Three strategies are implemented in the project:

- Fixed Spread Strategy: Maintains a relatively constant spread around the market price.
- Inventory-Aware Strategy: Adjusts quotes according to the market maker's current inventory.
- Adaptive Strategy: Adjusts quotes using inventory, market conditions, and order-flow signals.

The adaptive strategy is inspired by the Avellaneda–Stoikov market-making model.

## Market Scenarios

The benchmarking system evaluates the strategies under six different market conditions:

- Normal market conditions
- High volatility
- Sudden price movements
- Low liquidity
- Informed trading activity
- One-sided buying pressure

This helps compare how the strategies behave in both stable and challenging market conditions.

## Technologies Used

- Python
- NumPy
- Pandas
- Streamlit
- Plotly
- Pytest

## Installation and Setup

First, clone the repository:

    git clone https://github.com/Varsha-shekhawat/MarketMind
    cd MarketMind

Create a virtual environment:

    python -m venv .venv

Activate it on Windows PowerShell:

    .venv\Scripts\Activate.ps1

Install the dependencies:

    python -m pip install -r requirements.txt

## Running the Project

Run the automated tests:

    python -m pytest -q

Run the benchmark experiments:

    python -m src.experiments.benchmark --steps 200 --seeds 11 22 33 --output results

The benchmark runs three strategies across six market scenarios with three random seeds. The generated results and reports are saved in the results directory.

Launch the interactive dashboard:

    python -m streamlit run dashboard/app.py

## Project Objective

The main objective of MarketMind is to understand the challenges involved in building an automated market-making system. It focuses on balancing quote competitiveness with inventory management, execution risk, and protection against adverse selection.

The benchmark results are used to understand where each strategy performs well and where it struggles. An adaptive strategy is not expected to be profitable in every market condition, which makes evaluating its behaviour across different scenarios an important part of this project.

MarketMind is a simulated trading project and is not intended for live financial trading.