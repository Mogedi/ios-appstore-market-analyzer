# Copycat Finder (iOS) — Market Analysis Pipeline

This repo gives you a **turn‑key pipeline** to find profitable iOS app opportunities by analyzing:
1. **App Store charts** - Harvest trending apps across multiple countries
2. **Daily metrics** - Track rating velocity, release patterns, and momentum
3. **User sentiment** - Mine reviews for pain points and negative feedback
4. **Opportunity scoring** - Identify underserved niches with growth potential

> **Note:** Apple does **not** publish download counts or revenue. This pipeline uses **rating‑count velocity**, **review sentiment**, and **market gaps** as proxies for opportunity.

---

## 📁 Project Structure

```
copycat_finder/
├── cli.py                    # Main entry point
├── requirements.txt          # Dependencies (5 packages)
│
├── scripts/                  # Core functionality  
│   ├── analysis.py          # Opportunity scoring algorithms
│   ├── harvest.py           # App Store data collection
│   ├── reviews.py           # Review mining & sentiment
│   ├── database.py          # SQLite operations
│   └── niche.py             # Genre classification
│
├── helpers/                  # Supporting utilities
│   ├── configuration.py     # Settings management
│   ├── web_requests.py      # HTTP with retry logic
│   ├── data_validation.py   # Input sanitization
│   └── logging_setup.py     # Logging configuration
│
├── storage/                  # Data persistence
│   ├── databases/           # SQLite database files
│   └── logs/                # Application logs
│
└── results/                  # Analysis output (CSV files)
```

## 🚀 Quick Start

### 1. Install
```bash
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Test Everything Works
```bash
python cli.py test
# ✅ Runs 6 system tests in ~10 seconds
```

### 3. Run Analysis
```bash
# RECOMMENDED: Complete analysis with smart defaults
python cli.py analyze

# Quick test (single country, limited apps)
python cli.py analyze --countries US --limit-apps 25 --top-n 10

# Deep analysis (comprehensive market research)
python cli.py analyze --countries US,GB,DE,FR,JP,BR,CA,AU --max-pages 5
```

---

## 🎯 Commands

### `analyze` (Recommended)
**One command to rule them all** - Complete pipeline from data collection to results.

```bash
python cli.py analyze [options]
```

**Key Options:**
- `--countries` - Markets to analyze (default: `US,GB,DE,FR,JP`)
- `--limit-apps` - Limit for testing (e.g., `--limit-apps 25`)
- `--max-pages` - Review pages per app (default: 3, ~450 reviews)
- `--top-n` - Show only top N opportunities (default: all)
- `--output-dir` - Results directory (default: `results/`)
- `--include-metadata` - Add analysis parameters to CSV

### `test` (System Check)
**Quick verification** that everything works after setup or changes.

```bash
python cli.py test
```
Tests: Database init, API connectivity, HTTP requests, data validation, file operations.

### Individual Commands (Advanced)
```bash
python cli.py harvest     # Collect app data
python cli.py reviews     # Mine sentiment 
python cli.py score       # Generate scores
```

---

## 📊 How Scoring Works

The opportunity score combines 4 factors:

### 1. Momentum (Weight: 1.2)
7-day rating count velocity converted to z-score across all apps. Higher = trending up.

### 2. Pain Density (Weight: 1.0) 
Fraction of recent reviews that are:
- 1-2 star ratings, OR
- Very negative sentiment (VADER score < -0.3)

### 3. Iteration Speed (Weight: 0.8)
Inverse of mean days between app updates. Faster updates = higher score.

### 4. Localization Penalty (Weight: -0.6)
More supported languages = more entrenched = lower opportunity.

**Formula:**
```
opportunity_score = 1.2×momentum + 1.0×pain_density + 0.8×iteration_speed - 0.6×localization
```

**Edit weights in `scripts/analysis.py`**

---

## 💡 Usage Patterns

### Quick Market Scan (~30 min)
```bash
python cli.py analyze --countries US,GB,DE --max-pages 2 --top-n 25
```

### Balanced Analysis (~45 min) - **Recommended**
```bash
python cli.py analyze  # Uses smart defaults
```

### Deep Research (~90 min)
```bash
python cli.py analyze \
  --countries US,GB,DE,FR,JP,BR,CA,AU,IN,KR \
  --max-pages 5 --min-reviews 50 --include-metadata
```

### Testing & Development
```bash
python cli.py analyze --countries US --limit-apps 10 --top-n 5
```

---

## 📁 Output Management

**Automatic timestamping** prevents file collisions:
- `results/opportunity_analysis_20240315_143052.csv`

**Organize your results:**
```bash
# Add prefix
python cli.py analyze --output-prefix weekly
# → weekly_opportunity_analysis_20240315_143052.csv

# Custom directory
python cli.py analyze --output-dir analysis/march/

# Force overwrite (for automation)
python cli.py analyze --overwrite
```

**CSV Columns:**
`trackId`, `name`, `sellerName`, `primaryGenre`, `momentum_z`, `neg_pain_density`, `low_iteration_score`, `loc_norm`, `opportunity_score`, `review_sample`

---

## 🔧 Configuration

### Smart Defaults
- **Countries**: `US,GB,DE,FR,JP` (top 5 App Store revenue markets)
- **Charts**: `top-free,top-paid` (comprehensive coverage)
- **Reviews**: 3 pages per app (~450 reviews)
- **Rate Limiting**: 0.25s between API requests
- **Output**: `results/opportunity_analysis_[timestamp].csv`

### Environment Variables
```bash
export COPYCAT_DB_PATH="custom/path/database.sqlite"
export COPYCAT_LOG_LEVEL="DEBUG"
export COPYCAT_RATE_LIMIT_SLEEP="0.5"  # Slower requests
```

### Database Location
- **Default**: `storage/databases/appstore.sqlite`
- **Persistent**: Data accumulates across runs for trend analysis
- **Performance**: Connection pooling, WAL mode, optimized indexes

---

## 📅 Automation

### Daily Analysis (cron)
```bash
0 7 * * * cd /path/to/copycat_finder && python cli.py analyze --countries US,GB,DE --output-prefix daily
```

### Weekly Deep Dive
```bash
0 8 * * 1 cd /path/to/copycat_finder && python cli.py analyze --max-pages 5 --output-prefix weekly --include-metadata
```

---

## 🛠️ Dependencies

**Minimal & focused** (5 packages):
```
requests          # HTTP client
pandas            # Data analysis & CSV output  
numpy             # Numerical computing
vaderSentiment    # Sentiment analysis
tenacity          # HTTP retry logic
```

---

## 📊 Database Schema

**SQLite tables** for persistent data:
- **`apps`** - App metadata (name, seller, genre, price, description)
- **`app_versions`** - Version history (release notes, dates)
- **`charts`** - Daily rankings (country, chart position)
- **`metrics`** - Daily snapshots (rating counts, averages)
- **`reviews`** - User reviews with sentiment scores

**Historical data** enables trend analysis and momentum calculations.

---

## 🚨 Troubleshooting

### Common Issues
```bash
# Test system health
python cli.py test

# Check for rate limiting (increase sleep)
python cli.py analyze --sleep 0.5

# Debug mode
python cli.py analyze --log-level DEBUG

# Start with minimal data
python cli.py analyze --countries US --limit-apps 5
```

### Performance Tuning
- **Faster**: `--sleep 0.2` (risk of rate limits)
- **Safer**: `--sleep 0.5` (if getting HTTP 429 errors)
- **Testing**: `--limit-apps 10` (quick validation)

---

## 🔍 API Limits & Behavior

- **Chart limit**: 100 apps per country/chart (was 200, reduced due to API reliability)
- **Rate limiting**: Built-in delays and retry logic
- **Review mining**: Recent pages, varies by country
- **Data quality**: Input validation and sanitization throughout

---

## ⚖️ Legal & Ethics

This tool is for **research and analysis** purposes. Use responsibly and respect Apple's terms of service. The data comes from publicly available RSS feeds and APIs.

---

## 🤝 Support

**Logs**: Check `storage/logs/copycat_finder.log` for detailed information.
**Test**: Run `python cli.py test` to verify system health.
**Issues**: Review validation errors and API connectivity.