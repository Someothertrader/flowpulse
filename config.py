"""Configuration and exact TradingView watchlists for FlowPulse."""

import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
DB_PATH = os.environ.get("FLOWPULSE_DB", os.path.join(BASE_DIR, "flowpulse.db"))
ENV_PATH = os.path.join(BASE_DIR, ".env")

def _load_dotenv(path):
    if not os.path.isfile(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                ln = line.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                k, v = ln.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
    except OSError:
        pass

_load_dotenv(ENV_PATH)

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8090"))
WEBHOOK_SECRET = os.environ.get("TRADINGVIEW_WEBHOOK_SECRET", "flowpulse-local-secret")
AUTO_REFRESH_MINUTES = int(os.environ.get("FLOWPULSE_AUTO_REFRESH_MIN", "15"))

# Optional Basic Auth gate for public/cloud hosting (empty = no password prompt on localhost!)
FLOWPULSE_USERNAME = os.environ.get("FLOWPULSE_USERNAME", "felipe")
FLOWPULSE_PASSWORD = os.environ.get("FLOWPULSE_PASSWORD", "")

# Optional local API keys (loaded strictly server-side from .env)
ALPACA_API_KEY = os.environ.get("ALPACA_API_KEY", "")
ALPACA_SECRET_KEY = os.environ.get("ALPACA_SECRET_KEY", "")
FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "")
FRED_API_KEY = os.environ.get("FRED_API_KEY", "")

# ###FTD (Primary live proxy = ONEQ tracks Nasdaq Composite 1:1 on Alpaca; TV chart displays NASDAQ:IXIC)
FTD_UNIVERSE = [
    {"symbol": "ONEQ", "tv": "NASDAQ:ONEQ", "name": "Nasdaq Composite (ONEQ)", "short": "IXIC"},
    {"symbol": "^GSPC", "tv": "AMEX:SPY", "name": "S&P 500 Index", "short": "SPX"},
]

# ###ETFS/ MARKET FUNDS
INDEX_UNIVERSE = [
    {"symbol": "SPY", "tv": "AMEX:SPY", "name": "S&P 500 ETF", "short": "SPY"},
    {"symbol": "QQQ", "tv": "NASDAQ:QQQ", "name": "Nasdaq 100 ETF", "short": "QQQ"},
    {"symbol": "IWM", "tv": "AMEX:IWM", "name": "Russell 2000 ETF", "short": "IWM"},
    {"symbol": "EWY", "tv": "AMEX:EWY", "name": "South Korea ETF", "short": "EWY"},
    {"symbol": "EEM", "tv": "AMEX:EEM", "name": "Emerging Markets", "short": "EEM"},
    {"symbol": "KWEB", "tv": "AMEX:KWEB", "name": "China Internet", "short": "KWEB"},
]

# ###BREADTH (Equal-weight ratio checks)
BREADTH_ETFS = [
    {"symbol": "RSP", "tv": "AMEX:RSP", "name": "S&P Equal Weight", "short": "RSP"},
    {"symbol": "QQQE", "tv": "NASDAQ:QQQE", "name": "Nasdaq 100 Equal Wt", "short": "QQQE"},
]

# ###METRICS (Macro Regime)
METRICS_UNIVERSE = [
    {"symbol": "DX-Y.NYB", "tv": "TVC:DXY", "name": "US Dollar Index", "short": "DXY", "group": "fx"},
    {"symbol": "HYG", "tv": "AMEX:HYG", "name": "High Yield Credit", "short": "HYG", "group": "credit"},
    {"symbol": "TLT", "tv": "NASDAQ:TLT", "name": "20+ Yr Treasury", "short": "TLT", "group": "rates"},
    {"symbol": "^TNX", "tv": "TVC:US10Y", "name": "US 10Y Yield", "short": "US10Y", "group": "rates"},
    {"symbol": "^VIX", "tv": "TVC:VIX", "name": "Volatility Index", "short": "VIX", "group": "vol"},
    {"symbol": "^VIX3M", "tv": "CBOE:VIX3M", "name": "3M Volatility", "short": "VIX3M", "group": "vol"},
]

# ###COMMODITIES (Crypto, Metals, Oil, Futures)
COMMODITIES_UNIVERSE = [
    {"symbol": "BTC-USD", "tv": "BITSTAMP:BTCUSD", "name": "Bitcoin", "short": "BTC", "group": "crypto"},
    {"symbol": "ETH-USD", "tv": "COINBASE:ETHUSD", "name": "Ethereum", "short": "ETH", "group": "crypto"},
    {"symbol": "ZEC-USD", "tv": "COINBASE:ZECUSD", "name": "Zcash", "short": "ZEC", "group": "crypto"},
    {"symbol": "GC=F", "tv": "COMEX:GC1!", "name": "Gold Futures", "short": "GOLD", "group": "metals"},
    {"symbol": "SI=F", "tv": "TVC:SILVER", "name": "Silver Futures", "short": "SILVER", "group": "metals"},
    {"symbol": "CL=F", "tv": "TVC:USOIL", "name": "WTI Crude Oil", "short": "USOIL", "group": "energy"},
    {"symbol": "NQ=F", "tv": "CAPITALCOM:NAS100", "name": "Nasdaq 100 Futures", "short": "NAS100", "group": "index"},
]

# ###SECTOR ETFS (Exact 13 ETFs from Felipe's TradingView watchlist)
SECTOR_ETFS = [
    {"symbol": "XLK", "tv": "AMEX:XLK", "name": "Technology", "style": "Cyclical", "leaders": ["NVDA", "AAPL", "MSFT", "AVGO", "AMD"]},
    {"symbol": "XLC", "tv": "AMEX:XLC", "name": "Comm. Services", "style": "Cyclical", "leaders": ["META", "GOOGL", "NFLX", "TMUS", "DIS"]},
    {"symbol": "XLY", "tv": "AMEX:XLY", "name": "Cons. Discretionary", "style": "Cyclical", "leaders": ["AMZN", "TSLA", "HD", "MCD", "BKNG"]},
    {"symbol": "XLF", "tv": "AMEX:XLF", "name": "Financials", "style": "Cyclical", "leaders": ["JPM", "V", "MA", "GS", "BAC"]},
    {"symbol": "XLI", "tv": "AMEX:XLI", "name": "Industrials", "style": "Cyclical", "leaders": ["GE", "CAT", "RTX", "ETN", "LMT"]},
    {"symbol": "XLE", "tv": "AMEX:XLE", "name": "Energy", "style": "Cyclical", "leaders": ["XOM", "CVX", "COP", "SLB", "OXY"]},
    {"symbol": "XLB", "tv": "AMEX:XLB", "name": "Materials", "style": "Cyclical", "leaders": ["LIN", "FCX", "NEM", "SHW", "GOLD"]},
    {"symbol": "XLV", "tv": "AMEX:XLV", "name": "Health Care", "style": "Defensive", "leaders": ["LLY", "UNH", "JNJ", "ISRG", "VRTX"]},
    {"symbol": "XLP", "tv": "AMEX:XLP", "name": "Cons. Staples", "style": "Defensive", "leaders": ["COST", "WMT", "PG", "KO", "PEP"]},
    {"symbol": "XLU", "tv": "AMEX:XLU", "name": "Utilities", "style": "Defensive", "leaders": ["CEG", "VST", "NEE", "SO", "BE"]},
    {"symbol": "XRT", "tv": "AMEX:XRT", "name": "Retail", "style": "Cyclical", "leaders": ["AMZN", "COST", "WMT", "HD", "TGT"]},
    {"symbol": "XOP", "tv": "AMEX:XOP", "name": "Oil & Gas E&P", "style": "Cyclical", "leaders": ["XOM", "CVX", "COP", "OXY", "SLB"]},
    {"symbol": "KRE", "tv": "AMEX:KRE", "name": "Regional Banks", "style": "Cyclical", "leaders": ["JPM", "BAC", "PNC", "TFC", "FITB"]},
]

# ###THEMATIC ETFS (Exact 18 ETFs from Felipe's TradingView watchlist with verified US-listed top holdings)
THEMATIC_ETFS = [
    {"symbol": "SMH", "tv": "NASDAQ:SMH", "name": "Semiconductors", "theme": "Semiconductors", "thesis": "VanEck Semiconductor top US holdings.", "leaders": ["NVDA", "TSM", "AVGO", "TXN", "AMD"], "sector": "XLK"},
    {"symbol": "CIBR", "tv": "NASDAQ:CIBR", "name": "Cybersecurity", "theme": "Cybersecurity", "thesis": "First Trust NASDAQ Cybersecurity top holdings.", "leaders": ["CSCO", "PANW", "AVGO", "NET", "CRWD"], "sector": "XLK"},
    {"symbol": "NCLD", "tv": "NASDAQ:NCLD", "name": "Neo-Cloud", "theme": "Neo-Cloud", "thesis": "Roundhill Neocloud ETF actual top US holdings.", "leaders": ["CRWV", "NBIS", "HUT", "RIOT", "IREN"], "sector": "XLK"},
    {"symbol": "DRAM", "tv": "CBOE:DRAM", "name": "DRAM & Memory", "theme": "DRAM & Memory", "thesis": "Roundhill Memory ETF top US holdings (Samsung/SK hynix held via Korean swaps).", "leaders": ["MU", "STX", "WDC", "SNDK"], "sector": "XLK"},
    {"symbol": "LYTE", "tv": "CBOE:LYTE", "name": "Photonics & Light", "theme": "Photonics & Optical", "thesis": "Roundhill Photonics & Optics top US holdings (Zhongji/Eoptolink via swaps).", "leaders": ["COHR", "LITE", "CIEN", "FN"], "sector": "XLK"},
    {"symbol": "IGV", "tv": "CBOE:IGV", "name": "Software", "theme": "Software", "thesis": "iShares Expanded Tech-Software top holdings.", "leaders": ["PLTR", "PANW", "ORCL", "CRWD", "MSFT"], "sector": "XLK"},
    {"symbol": "SKYY", "tv": "NASDAQ:SKYY", "name": "Cloud Computing", "theme": "Cloud Computing", "thesis": "First Trust Cloud Computing top US holdings.", "leaders": ["IBM", "ANET", "AMZN", "MSFT", "GOOGL"], "sector": "XLK"},
    {"symbol": "MAGS", "tv": "CBOE:MAGS", "name": "Magnificent 7", "theme": "Magnificent 7", "thesis": "Roundhill Magnificent Seven equal-weight holdings.", "leaders": ["NVDA", "MSFT", "AAPL", "AMZN", "GOOGL"], "sector": "XLK"},
    {"symbol": "NLR", "tv": "NASDAQ:NLR", "name": "Nuclear & Uranium", "theme": "Nuclear & Uranium", "thesis": "VanEck Uranium & Nuclear top US holdings.", "leaders": ["CEG", "PEG", "CCJ", "BWXT", "OKLO"], "sector": "XLU"},
    {"symbol": "NASA", "tv": "AMEX:NASA", "name": "Space & Defense", "theme": "Space & Defense", "thesis": "Tema Space Innovators top US holdings (SpaceX via private SPV).", "leaders": ["RKLB", "VSAT", "SATS"], "sector": "XLI"},
    {"symbol": "QTUM", "tv": "NASDAQ:QTUM", "name": "Quantum", "theme": "Quantum Computing", "thesis": "Defiance Quantum ETF top US holdings.", "leaders": ["NET", "PLTR", "LSCC", "IONQ", "RGTI"], "sector": "XLK"},
    {"symbol": "BOTZ", "tv": "NASDAQ:BOTZ", "name": "Robotics & AI", "theme": "Robotics & AI", "thesis": "Global X Robotics & AI top US holdings (Fanuc/Keyence listed in Japan).", "leaders": ["ISRG", "ABB", "NVDA"], "sector": "XLI"},
    {"symbol": "WGMI", "tv": "NASDAQ:WGMI", "name": "Bitcoin Miners", "theme": "Bitcoin Miners", "thesis": "CoinShares Bitcoin Mining & Digital Power top holdings.", "leaders": ["CIFR", "HUT", "CRWV", "RIOT", "NBIS"], "sector": "XLK"},
    {"symbol": "XBI", "tv": "AMEX:XBI", "name": "Biotech", "theme": "Biotech", "thesis": "SPDR S&P Biotech top holdings.", "leaders": ["MRNA", "ALKS", "BIIB", "INSM", "VRTX"], "sector": "XLV"},
    {"symbol": "GNOM", "tv": "NASDAQ:GNOM", "name": "Genomics", "theme": "Genomics", "thesis": "Global X Genomics & Biotech top holdings.", "leaders": ["PRAX", "BMRN", "MRNA", "VRTX", "ILMN"], "sector": "XLV"},
    {"symbol": "GDX", "tv": "AMEX:GDX", "name": "Gold Miners", "theme": "Gold Miners", "thesis": "VanEck Gold Miners top holdings.", "leaders": ["NEM", "AEM", "GOLD", "WPM", "FNV"], "sector": "XLB"},
    {"symbol": "SOXL", "tv": "AMEX:SOXL", "name": "3x Bull Semis", "theme": "Levered Semis (Bull)", "thesis": "3x daily long NYSE Semiconductor Index top names.", "leaders": ["NVDA", "AVGO", "AMD", "TXN", "TSM"], "sector": "XLK"},
    {"symbol": "SOXS", "tv": "AMEX:SOXS", "name": "3x Bear Semis", "theme": "Levered Semis (Bear)", "thesis": "3x daily inverse NYSE Semiconductor Index top names.", "leaders": ["NVDA", "AVGO", "AMD", "TXN", "TSM"], "sector": "XLK"},
]

# Liquid stock universe backing Top 5 holdings, Breadth, >50/>200 EMA & Options Flow scans
STOCK_UNIVERSE = [
    # Semis & AI Servers
    {"symbol": "NVDA", "tv": "NASDAQ:NVDA", "name": "NVIDIA", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "AMD", "tv": "NASDAQ:AMD", "name": "AMD", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "AVGO", "tv": "NASDAQ:AVGO", "name": "Broadcom", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "MRVL", "tv": "NASDAQ:MRVL", "name": "Marvell Tech", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "TSM", "tv": "NYSE:TSM", "name": "TSMC", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "INTC", "tv": "NASDAQ:INTC", "name": "Intel", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "ARM", "tv": "NASDAQ:ARM", "name": "Arm Holdings", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "CBRS", "tv": "NASDAQ:CBRS", "name": "Cerebras Systems", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "TXN", "tv": "NASDAQ:TXN", "name": "Texas Instruments", "theme": "Semiconductors", "sector": "XLK"},
    {"symbol": "LSCC", "tv": "NASDAQ:LSCC", "name": "Lattice Semi", "theme": "Quantum Computing", "sector": "XLK"},
    # Neo-Cloud & AI Infra
    {"symbol": "NBIS", "tv": "NASDAQ:NBIS", "name": "Nebius Group", "theme": "Neo-Cloud", "sector": "XLK"},
    {"symbol": "CRWV", "tv": "NASDAQ:CRWV", "name": "CoreWeave", "theme": "Neo-Cloud", "sector": "XLK"},
    {"symbol": "HUT", "tv": "NASDAQ:HUT", "name": "Hut 8 Corp", "theme": "Neo-Cloud", "sector": "XLK"},
    {"symbol": "CIFR", "tv": "NASDAQ:CIFR", "name": "Cipher Mining", "theme": "Bitcoin Miners", "sector": "XLK"},
    {"symbol": "ALAB", "tv": "NASDAQ:ALAB", "name": "Astera Labs", "theme": "Neo-Cloud", "sector": "XLK"},
    {"symbol": "DELL", "tv": "NYSE:DELL", "name": "Dell Tech", "theme": "Neo-Cloud", "sector": "XLK"},
    {"symbol": "HPE", "tv": "NYSE:HPE", "name": "HP Enterprise", "theme": "Neo-Cloud", "sector": "XLK"},
    # Photonics & Optical
    {"symbol": "AAOI", "tv": "NASDAQ:AAOI", "name": "Applied Opto", "theme": "Photonics & Optical", "sector": "XLK"},
    {"symbol": "LITE", "tv": "NASDAQ:LITE", "name": "Lumentum", "theme": "Photonics & Optical", "sector": "XLK"},
    {"symbol": "COHR", "tv": "NYSE:COHR", "name": "Coherent", "theme": "Photonics & Optical", "sector": "XLK"},
    {"symbol": "CIEN", "tv": "NYSE:CIEN", "name": "Ciena Corp", "theme": "Photonics & Optical", "sector": "XLK"},
    {"symbol": "FN", "tv": "NYSE:FN", "name": "Fabrinet", "theme": "Photonics & Optical", "sector": "XLK"},
    {"symbol": "CRDO", "tv": "NASDAQ:CRDO", "name": "Credo Tech", "theme": "Photonics & Optical", "sector": "XLK"},
    # Memory / DRAM
    {"symbol": "MU", "tv": "NASDAQ:MU", "name": "Micron Tech", "theme": "DRAM & Memory", "sector": "XLK"},
    {"symbol": "SNDK", "tv": "NASDAQ:SNDK", "name": "SanDisk", "theme": "DRAM & Memory", "sector": "XLK"},
    {"symbol": "WDC", "tv": "NASDAQ:WDC", "name": "Western Digital", "theme": "DRAM & Memory", "sector": "XLK"},
    {"symbol": "STX", "tv": "NASDAQ:STX", "name": "Seagate", "theme": "DRAM & Memory", "sector": "XLK"},
    # Cybersecurity
    {"symbol": "CSCO", "tv": "NASDAQ:CSCO", "name": "Cisco Systems", "theme": "Cybersecurity", "sector": "XLK"},
    {"symbol": "NET", "tv": "NYSE:NET", "name": "Cloudflare", "theme": "Cybersecurity", "sector": "XLK"},
    {"symbol": "CRWD", "tv": "NASDAQ:CRWD", "name": "CrowdStrike", "theme": "Cybersecurity", "sector": "XLK"},
    {"symbol": "PANW", "tv": "NASDAQ:PANW", "name": "Palo Alto Net", "theme": "Cybersecurity", "sector": "XLK"},
    {"symbol": "OKTA", "tv": "NASDAQ:OKTA", "name": "Okta", "theme": "Cybersecurity", "sector": "XLK"},
    {"symbol": "FTNT", "tv": "NASDAQ:FTNT", "name": "Fortinet", "theme": "Cybersecurity", "sector": "XLK"},
    {"symbol": "ZS", "tv": "NASDAQ:ZS", "name": "Zscaler", "theme": "Cybersecurity", "sector": "XLK"},
    # Software, Cloud & Mag 7
    {"symbol": "ANET", "tv": "NYSE:ANET", "name": "Arista Networks", "theme": "Cloud Computing", "sector": "XLK"},
    {"symbol": "MSFT", "tv": "NASDAQ:MSFT", "name": "Microsoft", "theme": "Software", "sector": "XLK"},
    {"symbol": "AAPL", "tv": "NASDAQ:AAPL", "name": "Apple", "theme": "Magnificent 7", "sector": "XLK"},
    {"symbol": "META", "tv": "NASDAQ:META", "name": "Meta Platforms", "theme": "Magnificent 7", "sector": "XLC"},
    {"symbol": "GOOGL", "tv": "NASDAQ:GOOGL", "name": "Alphabet", "theme": "Magnificent 7", "sector": "XLC"},
    {"symbol": "AMZN", "tv": "NASDAQ:AMZN", "name": "Amazon", "theme": "Cloud Computing", "sector": "XLY"},
    {"symbol": "TSLA", "tv": "NASDAQ:TSLA", "name": "Tesla", "theme": "Robotics & AI", "sector": "XLY"},
    {"symbol": "PLTR", "tv": "NASDAQ:PLTR", "name": "Palantir", "theme": "Software", "sector": "XLK"},
    {"symbol": "CRM", "tv": "NYSE:CRM", "name": "Salesforce", "theme": "Software", "sector": "XLK"},
    {"symbol": "NOW", "tv": "NYSE:NOW", "name": "ServiceNow", "theme": "Software", "sector": "XLK"},
    {"symbol": "SNOW", "tv": "NYSE:SNOW", "name": "Snowflake", "theme": "Cloud Computing", "sector": "XLK"},
    {"symbol": "ORCL", "tv": "NYSE:ORCL", "name": "Oracle", "theme": "Cloud Computing", "sector": "XLK"},
    # Nuclear, Space, Quantum, Robotics, Miners
    {"symbol": "CEG", "tv": "NASDAQ:CEG", "name": "Constellation", "theme": "Nuclear & Uranium", "sector": "XLU"},
    {"symbol": "PEG", "tv": "NYSE:PEG", "name": "PSEG", "theme": "Nuclear & Uranium", "sector": "XLU"},
    {"symbol": "BWXT", "tv": "NYSE:BWXT", "name": "BWX Technologies", "theme": "Nuclear & Uranium", "sector": "XLI"},
    {"symbol": "VST", "tv": "NYSE:VST", "name": "Vistra", "theme": "Nuclear & Uranium", "sector": "XLU"},
    {"symbol": "CCJ", "tv": "NYSE:CCJ", "name": "Cameco", "theme": "Nuclear & Uranium", "sector": "XLE"},
    {"symbol": "OKLO", "tv": "NYSE:OKLO", "name": "Oklo", "theme": "Nuclear & Uranium", "sector": "XLU"},
    {"symbol": "BE", "tv": "NYSE:BE", "name": "Bloom Energy", "theme": "Nuclear & Uranium", "sector": "XLU"},
    {"symbol": "RKLB", "tv": "NASDAQ:RKLB", "name": "Rocket Lab", "theme": "Space & Defense", "sector": "XLI"},
    {"symbol": "VSAT", "tv": "NASDAQ:VSAT", "name": "Viasat", "theme": "Space & Defense", "sector": "XLC"},
    {"symbol": "SATS", "tv": "NASDAQ:SATS", "name": "EchoStar", "theme": "Space & Defense", "sector": "XLC"},
    {"symbol": "ASTS", "tv": "NASDAQ:ASTS", "name": "AST SpaceMobile", "theme": "Space & Defense", "sector": "XLC"},
    {"symbol": "LMT", "tv": "NYSE:LMT", "name": "Lockheed Martin", "theme": "Space & Defense", "sector": "XLI"},
    {"symbol": "RTX", "tv": "NYSE:RTX", "name": "RTX Corp", "theme": "Space & Defense", "sector": "XLI"},
    {"symbol": "GE", "tv": "NYSE:GE", "name": "GE Aerospace", "theme": "Space & Defense", "sector": "XLI"},
    {"symbol": "IONQ", "tv": "NYSE:IONQ", "name": "IonQ", "theme": "Quantum Computing", "sector": "XLK"},
    {"symbol": "RGTI", "tv": "NASDAQ:RGTI", "name": "Rigetti", "theme": "Quantum Computing", "sector": "XLK"},
    {"symbol": "IBM", "tv": "NYSE:IBM", "name": "IBM", "theme": "Quantum Computing", "sector": "XLK"},
    {"symbol": "ISRG", "tv": "NASDAQ:ISRG", "name": "Intuitive Surgical", "theme": "Robotics & AI", "sector": "XLV"},
    {"symbol": "ABB", "tv": "NYSE:ABB", "name": "ABB Ltd", "theme": "Robotics & AI", "sector": "XLI"},
    {"symbol": "SYK", "tv": "NYSE:SYK", "name": "Stryker", "theme": "Robotics & AI", "sector": "XLV"},
    {"symbol": "IREN", "tv": "NASDAQ:IREN", "name": "IREN Ltd", "theme": "Bitcoin Miners", "sector": "XLK"},
    {"symbol": "MARA", "tv": "NASDAQ:MARA", "name": "MARA Holdings", "theme": "Bitcoin Miners", "sector": "XLK"},
    {"symbol": "CLSK", "tv": "NASDAQ:CLSK", "name": "CleanSpark", "theme": "Bitcoin Miners", "sector": "XLK"},
    {"symbol": "RIOT", "tv": "NASDAQ:RIOT", "name": "Riot Platforms", "theme": "Bitcoin Miners", "sector": "XLK"},
    {"symbol": "BTDR", "tv": "NASDAQ:BTDR", "name": "Bitdeer", "theme": "Bitcoin Miners", "sector": "XLK"},
    # Biotech, Genomics, Gold Miners, Financials, Energy
    {"symbol": "VRTX", "tv": "NASDAQ:VRTX", "name": "Vertex", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "ALKS", "tv": "NASDAQ:ALKS", "name": "Alkermes", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "BIIB", "tv": "NASDAQ:BIIB", "name": "Biogen", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "INSM", "tv": "NASDAQ:INSM", "name": "Insmed", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "REGN", "tv": "NASDAQ:REGN", "name": "Regeneron", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "ALNY", "tv": "NASDAQ:ALNY", "name": "Alnylam", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "MRNA", "tv": "NASDAQ:MRNA", "name": "Moderna", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "LLY", "tv": "NYSE:LLY", "name": "Eli Lilly", "theme": "Biotech", "sector": "XLV"},
    {"symbol": "PRAX", "tv": "NASDAQ:PRAX", "name": "Praxis Prec.", "theme": "Genomics", "sector": "XLV"},
    {"symbol": "BMRN", "tv": "NASDAQ:BMRN", "name": "BioMarin", "theme": "Genomics", "sector": "XLV"},
    {"symbol": "ILMN", "tv": "NASDAQ:ILMN", "name": "Illumina", "theme": "Genomics", "sector": "XLV"},
    {"symbol": "CRSP", "tv": "NASDAQ:CRSP", "name": "CRISPR Therap.", "theme": "Genomics", "sector": "XLV"},
    {"symbol": "NTLA", "tv": "NASDAQ:NTLA", "name": "Intellia", "theme": "Genomics", "sector": "XLV"},
    {"symbol": "NEM", "tv": "NYSE:NEM", "name": "Newmont", "theme": "Gold Miners", "sector": "XLB"},
    {"symbol": "AEM", "tv": "NYSE:AEM", "name": "Agnico Eagle", "theme": "Gold Miners", "sector": "XLB"},
    {"symbol": "GOLD", "tv": "NYSE:GOLD", "name": "Barrick Gold", "theme": "Gold Miners", "sector": "XLB"},
    {"symbol": "FNV", "tv": "NYSE:FNV", "name": "Franco-Nevada", "theme": "Gold Miners", "sector": "XLB"},
    {"symbol": "WPM", "tv": "NYSE:WPM", "name": "Wheaton Prec.", "theme": "Gold Miners", "sector": "XLB"},
    {"symbol": "MSTR", "tv": "NASDAQ:MSTR", "name": "Strategy", "theme": "Crypto Equities", "sector": "XLK"},
    {"symbol": "COIN", "tv": "NASDAQ:COIN", "name": "Coinbase", "theme": "Crypto Equities", "sector": "XLF"},
    {"symbol": "HOOD", "tv": "NASDAQ:HOOD", "name": "Robinhood", "theme": "Crypto Equities", "sector": "XLF"},
    {"symbol": "JPM", "tv": "NYSE:JPM", "name": "JPMorgan", "theme": "Financials", "sector": "XLF"},
    {"symbol": "XOM", "tv": "NYSE:XOM", "name": "Exxon Mobil", "theme": "Energy", "sector": "XLE"},
]

# Major Index & Theme ETFs ALWAYS scanned first for daily Call/Put flows
MAJOR_OPT_ETFS = ["SPY", "QQQ", "IWM", "SMH", "CIBR"]

# Focused leaders scanned for Unusual Options Flow (Major ETFs first so they are never truncated!)
OPTIONS_SCAN_SYMBOLS = MAJOR_OPT_ETFS + [
    "NVDA", "AVGO", "AMD", "MRVL", "CBRS", "TSM", "INTC", "ARM",
    "CRWD", "PANW", "NET", "OKTA", "PLTR",
    "NBIS", "CRWV", "IREN", "HUT", "ALAB",
    "MU", "STX", "WDC", "COHR", "LITE", "CRDO",
    "AAPL", "MSFT", "META", "AMZN", "GOOGL", "TSLA",
    "MSTR", "COIN", "HOOD",
    "RKLB", "ASTS", "IONQ", "CEG", "OKLO", "BE",
    "LLY", "NEM", "TLT", "XLF", "XLE",
]

DEFAULT_INFLATION_CONFIG = {
    "as_of": "Demo Baseline (Editable)",
    "cpi_yoy": 2.7,
    "core_cpi_yoy": 3.1,
    "cpi_mom": 0.2,
    "pce_yoy": 2.4,
    "core_pce_yoy": 2.7,
    "fed_target": 2.0,
    "notes": "Update after each CPI/PCE print (or add a free FRED_API_KEY in .env later).",
}


# Official S&P 500 constituent list (used strictly for Market Breadth & >50/>200 EMA)
SP500_PATH = os.path.join(BASE_DIR, "sp500_symbols.json")


def _load_sp500_symbols():
    if not os.path.isfile(SP500_PATH):
        return []
    try:
        with open(SP500_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        raw = data.get("symbols") or []
        return sorted({str(s).strip().upper() for s in raw if s})
    except Exception:
        return []


SP500_SYMBOLS = _load_sp500_symbols()


def all_symbols():
    seen = set()
    out = []
    for grp in (FTD_UNIVERSE, INDEX_UNIVERSE, BREADTH_ETFS, METRICS_UNIVERSE, COMMODITIES_UNIVERSE, SECTOR_ETFS, THEMATIC_ETFS, STOCK_UNIVERSE):
        for item in grp:
            s = item["symbol"]
            if s not in seen:
                seen.add(s)
                out.append(s)
    return out


def us_equity_etf_symbols():
    """Symbols directly supported by Alpaca Stock/ETF Data API."""
    return [s for s in all_symbols() if not s.startswith("^") and "=" not in s and "-USD" not in s and ".NYB" not in s]


def tv_symbol_map():
    mapping = {}
    for grp in (FTD_UNIVERSE, INDEX_UNIVERSE, BREADTH_ETFS, METRICS_UNIVERSE, COMMODITIES_UNIVERSE, SECTOR_ETFS, THEMATIC_ETFS, STOCK_UNIVERSE):
        for item in grp:
            mapping[item["symbol"].upper()] = item["tv"]
    return mapping


def meta_map():
    mapping = {}
    for grp in (FTD_UNIVERSE, INDEX_UNIVERSE, BREADTH_ETFS, METRICS_UNIVERSE, COMMODITIES_UNIVERSE, SECTOR_ETFS, THEMATIC_ETFS, STOCK_UNIVERSE):
        for item in grp:
            mapping[item["symbol"].upper()] = item
    return mapping
