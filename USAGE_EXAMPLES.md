# Usage Examples & Parameter Guide

## ✨ New Smart Defaults

All commands now have optimized defaults that balance data quality with processing time. **You can run the full pipeline with just:**

```bash
python -m copycat_finder.cli harvest
python -m copycat_finder.cli reviews  
python -m copycat_finder.cli score
```

## 📊 Usage Patterns by Analysis Depth

### Quick Market Scan (~15 minutes total)
Perfect for daily monitoring or testing new markets:

```bash
# Harvest top 5 markets
python -m copycat_finder.cli harvest --countries US,GB,DE

# Get sentiment from US market only, 1 page per app
python -m copycat_finder.cli reviews --countries US --max-pages 1

# Focus on top 25 opportunities
python -m copycat_finder.cli score --top-n 25 --min-reviews 10
```

### Balanced Analysis (~45 minutes total) 
Recommended for weekly opportunity analysis:

```bash
# Default harvest (US,GB,DE,FR,JP - top 5 revenue markets)
python -m copycat_finder.cli harvest

# Default review collection (US,GB,DE, 3 pages = ~450 reviews per app)
python -m copycat_finder.cli reviews

# Quality-filtered results  
python -m copycat_finder.cli score --min-reviews 20 --top-n 50
```

### Deep Market Research (~90 minutes total)
For comprehensive competitive analysis:

```bash
# Comprehensive country coverage
python -m copycat_finder.cli harvest --countries US,GB,DE,FR,JP,BR,CA,AU,IN,KR

# Deep sentiment analysis
python -m copycat_finder.cli reviews --countries US,GB,DE,FR --max-pages 5

# Full opportunity landscape
python -m copycat_finder.cli score --min-reviews 50 --include-metadata
```

## 🎛️ Parameter Reference & Tuning Guide

### Country Selection Strategy

**Revenue-focused (recommended):**
- `--countries US,GB,DE,FR,JP` - Top 5 App Store revenue markets
- `--countries US,GB,DE,FR,JP,BR,CA,AU` - Top 8 (adds emerging markets)

**English-speaking markets:**
- `--countries US,GB,CA,AU` - Pure English markets for easier analysis

**Testing/Development:**  
- `--countries US` - Single market for quick testing

### Review Collection Tuning

**Page counts (each page ≈ 150 reviews):**
- `--max-pages 1` - Quick sentiment trend (150 reviews)
- `--max-pages 3` - Good statistical sample (450 reviews) - **Default**
- `--max-pages 5` - Deep analysis (750 reviews)
- `--max-pages 10` - Comprehensive pain point analysis (1500 reviews)

**Quality vs. Speed:**
- `--max-reviews 200` - Focus on recent reviews only
- `--max-reviews 500` - Balanced sample size - **Default**
- `--max-reviews 1000` - Large sample for statistical confidence

### Analysis Filtering

**Minimum review thresholds:**
- `--min-reviews 5` - Include newer apps (higher noise)
- `--min-reviews 10` - Good balance - **Default**
- `--min-reviews 50` - Only established apps (lower noise)

**Result focusing:**
- `--top-n 25` - Actionable shortlist for immediate analysis
- `--top-n 100` - Broader market overview
- No limit - See everything (can be overwhelming)

## 📁 Output Management

### Collision-Free File Naming

By default, files are timestamped to prevent collisions:

```bash
# Creates: opportunity_scores_20240115_143052.csv
python -m copycat_finder.cli score

# Custom prefix: daily_analysis_opportunity_scores_20240115_143052.csv  
python -m copycat_finder.cli score --output-prefix daily_analysis

# Organized by date
python -m copycat_finder.cli score --output-dir results/2024-01/
```

### Force Overwrite (for automation)

```bash
# Always writes to same filename (good for scripts that expect consistent names)
python -m copycat_finder.cli score --overwrite
```

## 🏃 Rate Limiting & Performance

### Sleep Settings (delay between API requests)

**Harvest speeds:**
- `--sleep 0.1` - Fast but risky (may hit rate limits)
- `--sleep 0.2` - Safe default balance - **Default**
- `--sleep 0.5` - Conservative (use if getting 429 errors)

**Review collection speeds:**
- `--sleep 0.2` - Fast
- `--sleep 0.3` - Safe default - **Default** 
- `--sleep 0.5` - Conservative

### Performance vs. Data Quality Trade-offs

| Setting | Time | Data Quality | Use Case |
|---------|------|-------------|----------|
| `--countries US --max-pages 1` | 5 min | Good trends | Daily monitoring |
| Default settings | 30 min | High quality | Weekly analysis |
| `--countries US,GB,DE,FR,JP,BR,CA,AU,IN,KR --max-pages 5` | 90 min | Comprehensive | Monthly deep dive |

## 🔧 Debugging & Logging

```bash
# Verbose logging for troubleshooting
python -m copycat_finder.cli harvest --log-level DEBUG

# Save logs for later analysis  
python -m copycat_finder.cli harvest --log-file analysis_2024-01-15.log

# Monitor progress in real-time
python -m copycat_finder.cli harvest --log-level INFO | tee harvest.log
```

## 🤖 Automation Examples

### Daily Cron Job
```bash
0 7 * * * cd /path/to/copycat_finder && python -m copycat_finder.cli harvest && python -m copycat_finder.cli reviews --countries US,GB --max-pages 2 && python -m copycat_finder.cli score --top-n 25 --output-prefix daily
```

### Weekly Deep Analysis
```bash  
0 8 * * 1 cd /path/to/copycat_finder && python -m copycat_finder.cli harvest --countries US,GB,DE,FR,JP,BR,CA,AU && python -m copycat_finder.cli reviews --max-pages 5 && python -m copycat_finder.cli score --min-reviews 25 --output-prefix weekly --include-metadata
```