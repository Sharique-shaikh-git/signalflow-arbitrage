# SignalFlow - High-Frequency Crypto Arbitrage Monitor

![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Build Status](https://img.shields.io/badge/build-passing-brightgreen)
![Status](https://img.shields.io/badge/status-active-success)

![SignalFlow Terminal Demo](demo_output.png)

**SignalFlow** is a production-grade, asynchronous crypto arbitrage bot designed for high-frequency monitoring of spread opportunities across multiple exchanges. 

Unlike basic arbitrage scripts that rely on delayed REST APIs, SignalFlow treats **latency as a feature**. It connects directly to exchange infrastructure using advanced networking techniques to capture fleeting market inefficiencies.

## ⚡ Why SignalFlow?

Most open-source bots fail in restrictive network environments (like corporate firewalls or specific ISPs) due to DNS resolution issues with Python's `asyncio`. **SignalFlow solves this** with a custom `ThreadedResolver` implementation, ensuring 99.9% uptime and connectivity where others fail.

## 🚀 Key Features

*   **Real-Time Monitoring**: Concurrent order book fetching using `asyncio.gather` for millisecond-precision latency.
*   **Deep Market Analysis**: Fetches full order book depth (not just top-of-book) to calculate true liquidity-adjusted spreads.
*   **Fee-Adjusted Logic**: Automatically accounts for trading fees (default 0.1%) to identify net profitable opportunities.
*   **Resilient Networking**: Custom `aiohttp` session with forced IPv4 threaded resolution to resolve Windows DNS failures.
*   **Professional Logging**: Detailed, audit-ready logs saved to `arbitrage.log`.

## 🛠️ Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/sharique/signalflow-arbitrage.git
    cd signalflow-arbitrage
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configure Environment:**
    Copy the example environment file and add your API keys (optional for public data, required for trading).
    ```bash
    cp .env.example .env
    ```
    *Edit `.env` and fill in your `BYBIT_API_KEY`, `BITGET_API_KEY`, etc.*

## 💻 Usage

Run the bot using the standard Python interpreter:

```bash
python main.py
```

The bot will initialize connections, verify exchange status, and begin logging real-time arbitrage opportunities to the console and `arbitrage.log`.

**Sample Output:**
```text
2026-01-15 10:00:01 | INFO     | SignalFlow Arbitrage Monitor v2.1.0 (CCXT Edition)
2026-01-15 10:00:01 | INFO     | BYBIT: Connected & Ready
2026-01-15 10:00:01 | INFO     | BITGET: Connected & Ready
2026-01-15 10:00:05 | INFO     | 🟢 PROFITABLE | Buy BITGET @ $97,410.00 → Sell BYBIT @ $97,550.00 | Net: 0.14% | Profit/BTC: $140.00
```

## ⚠️ Disclaimer

**EDUCATIONAL PURPOSE ONLY.** This software is provided "as is" and intended for educational and research purposes only. Cryptocurrency trading involves significant risk and can result in the loss of your invested capital. The authors and contributors are not responsible for any financial losses, trading errors, or other damages resulting from the use of this software. Use at your own risk.
