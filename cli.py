import argparse
import sys
import time
import os
from datetime import datetime, date
import pandas as pd

from scripts.database import init_db, connect, insert_review
from helpers.config import DEFAULT_COUNTRIES, DEFAULT_CHARTS
from scripts.harvest import harvest_daily
from scripts.reviews import fetch_reviews_for_app
from scripts.analysis import build_opportunity_scores
from helpers.logging_setup import setup_logging, get_logger

def cmd_harvest(args):
    logger = get_logger()
    logger.info(f"Starting harvest for {len(args.countries)} countries and {len(args.charts)} charts")
    init_db(args.db)
    with connect(args.db) as conn:
        n = harvest_daily(conn, countries=args.countries, charts=args.charts, sleep=args.sleep)
        logger.info(f"Harvested {n} unique apps and stored today's charts/metrics")
        print(f"Harvested {n} unique apps and stored today's charts/metrics.")

def cmd_reviews(args):
    logger = get_logger()
    logger.info("Starting review collection")
    init_db(args.db)
    with connect(args.db) as conn:
        # Pull trackIds of interest: today's charted apps (fast path)
        today = date.today().isoformat()
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT trackId FROM charts WHERE date = ?", (today,))
        rows = cur.fetchall()
        track_ids = [r[0] for r in rows]
        if not track_ids:
            logger.warning("No charted apps found for today")
            print("No charted apps found for today. Run 'harvest' first.")
            return
        logger.info(f"Found {len(track_ids)} apps to collect reviews for")
        print(f"Fetching reviews for {len(track_ids)} apps across {len(args.countries)} countries...")
        for tid in track_ids[:args.limit_apps] if args.limit_apps else track_ids:
            for country in args.countries:
                try:
                    reviews = fetch_reviews_for_app(tid, country, max_pages=args.max_pages)
                    for rev in reviews[:args.max_reviews]:
                        insert_review(conn, rev)
                    logger.debug(f"Collected {len(reviews)} reviews for app {tid} in {country}")
                    time.sleep(args.sleep)
                except Exception as e:
                    logger.error(f"Failed to collect reviews for app {tid} in {country}: {e}")
                    print(f"[warn] reviews {tid} {country}: {e}")

def cmd_score(args):
    logger = get_logger()
    logger.info("Starting opportunity scoring")
    with connect(args.db) as conn:
        df = build_opportunity_scores(conn)
        if df.empty:
            logger.warning("No data available for scoring")
            print("No data to score. Run 'harvest' (and optionally 'reviews') first.")
            return
        
        # Apply filters if specified
        if args.min_reviews:
            df = df[df['review_sample'] >= args.min_reviews]
            logger.info(f"Filtered to {len(df)} apps with >= {args.min_reviews} reviews")
        
        if args.top_n:
            df = df.head(args.top_n)
            logger.info(f"Limited output to top {args.top_n} opportunities")
        
        logger.info(f"Generated scores for {len(df)} apps")
        
        if args.out:
            # Generate collision-free filename if needed
            output_path = _get_output_path(args.out, args.output_prefix, args.output_dir, args.overwrite)
            
            # Add metadata if requested
            if args.include_metadata:
                df = _add_metadata_to_dataframe(df, args)
            
            df.to_csv(output_path, index=False)
            logger.info(f"Saved scores to {output_path}")
            print(f"Saved scores to {output_path}")
        else:
            print(df.head(20).to_string())

def cmd_analyze(args):
    """Complete end-to-end analysis pipeline"""
    logger = get_logger()
    
    print("🚀 Starting complete market analysis...")
    print(f"📊 Countries: {', '.join(args.countries)}")
    print(f"📈 Charts: {', '.join(args.charts)}")
    print(f"💬 Review depth: {args.max_pages} pages per app")
    print()
    
    try:
        # Phase 1: Harvest app data
        print("📱 Phase 1/3: Harvesting app data from App Store charts...")
        logger.info(f"Starting harvest phase for {len(args.countries)} countries and {len(args.charts)} charts")
        
        init_db(args.db)
        with connect(args.db) as conn:
            n_apps = harvest_daily(conn, countries=args.countries, charts=args.charts, sleep=args.sleep)
            logger.info(f"Harvested {n_apps} unique apps")
            print(f"   ✅ Collected data for {n_apps} unique apps")
        
        # Phase 2: Collect reviews for sentiment analysis
        print("\\n💬 Phase 2/3: Mining user reviews for sentiment analysis...")
        logger.info("Starting review collection phase")
        
        with connect(args.db) as conn:
            # Get today's charted apps
            today = date.today().isoformat()
            cur = conn.cursor()
            cur.execute("SELECT DISTINCT trackId FROM charts WHERE date = ?", (today,))
            rows = cur.fetchall()
            track_ids = [r[0] for r in rows]
            
            if not track_ids:
                logger.warning("No charted apps found for today")
                print("   ⚠️  No apps found to analyze. This shouldn't happen after harvest.")
                return
            
            # Apply app limit if specified
            if args.limit_apps:
                track_ids = track_ids[:args.limit_apps]
                print(f"   📝 Limited to analyzing {len(track_ids)} apps")
            
            logger.info(f"Collecting reviews for {len(track_ids)} apps across {len(args.countries)} countries")
            print(f"   📝 Analyzing reviews for {len(track_ids)} apps across {len(args.countries)} countries...")
            
            total_reviews = 0
            for i, tid in enumerate(track_ids, 1):
                if i % 10 == 0:  # Progress update every 10 apps
                    print(f"   📊 Progress: {i}/{len(track_ids)} apps processed")
                
                for country in args.countries:
                    try:
                        reviews = fetch_reviews_for_app(tid, country, max_pages=args.max_pages)
                        for rev in reviews[:args.max_reviews]:
                            insert_review(conn, rev)
                        total_reviews += len(reviews[:args.max_reviews])
                        logger.debug(f"Collected {len(reviews)} reviews for app {tid} in {country}")
                        time.sleep(args.sleep)
                    except Exception as e:
                        logger.error(f"Failed to collect reviews for app {tid} in {country}: {e}")
            
            print(f"   ✅ Collected {total_reviews} total reviews")
        
        # Phase 3: Generate opportunity scores
        print("\\n🎯 Phase 3/3: Computing opportunity scores...")
        logger.info("Starting opportunity scoring phase")
        
        with connect(args.db) as conn:
            df = build_opportunity_scores(conn)
            if df.empty:
                logger.warning("No data available for scoring")
                print("   ❌ Unable to generate scores - no data available")
                return
            
            # Apply filters
            original_count = len(df)
            if args.min_reviews:
                df = df[df['review_sample'] >= args.min_reviews]
                logger.info(f"Filtered to {len(df)} apps with >= {args.min_reviews} reviews")
                print(f"   🔍 Filtered to {len(df)} apps with sufficient reviews (>= {args.min_reviews})")
            
            if args.top_n:
                df = df.head(args.top_n)
                logger.info(f"Limited output to top {args.top_n} opportunities")
                print(f"   🏆 Focusing on top {args.top_n} opportunities")
            
            logger.info(f"Generated scores for {len(df)} apps")
            
            # Generate output
            output_path = _get_output_path(args.out, args.output_prefix, args.output_dir, args.overwrite)
            
            # Add metadata
            if args.include_metadata:
                df = _add_metadata_to_dataframe(df, args)
            
            df.to_csv(output_path, index=False)
            logger.info(f"Saved scores to {output_path}")
            
        # Success summary
        print(f"\\n🎉 Analysis complete! Results saved to: {output_path}")
        print(f"📈 Found {len(df)} opportunities")
        if len(df) > 0:
            top_score = df.iloc[0]['opportunity_score'] if 'opportunity_score' in df.columns else 'N/A'
            print(f"🏆 Top opportunity score: {top_score}")
        print(f"📊 Analyzed {n_apps} apps across {len(args.countries)} countries")
        print(f"💬 Processed {total_reviews} user reviews")
            
    except Exception as e:
        logger.error(f"Analysis pipeline failed: {e}")
        print(f"\\n❌ Analysis failed: {e}")
        print("Check logs for detailed error information.")
        raise

def cmd_test(args):
    """Quick system test to verify all components work"""
    logger = get_logger()
    print("🧪 Running system tests to verify all components...")
    
    tests_passed = 0
    total_tests = 6
    
    try:
        # Test 1: Database initialization
        print("1/6 Testing database initialization...")
        init_db(args.db)
        print("  ✅ Database created successfully")
        tests_passed += 1
        
        # Test 2: API connectivity (small request)
        print("2/6 Testing Apple RSS API connectivity...")
        from scripts.harvest import fetch_chart
        test_apps = list(fetch_chart("US", "top-free", limit=5))
        if len(test_apps) > 0:
            print(f"  ✅ Successfully fetched {len(test_apps)} apps from API")
            tests_passed += 1
        else:
            print("  ❌ No apps returned from API")
        
        # Test 3: Database operations
        print("3/6 Testing database operations...")
        with connect(args.db) as conn:
            from scripts.database import upsert_app
            # Test with one of the fetched apps
            if test_apps:
                test_app = test_apps[0]
                upsert_app(conn, test_app)
                print("  ✅ Database write operations working")
                tests_passed += 1
            else:
                print("  ⚠️  Skipped (no test data from API)")
        
        # Test 4: Web requests module
        print("4/6 Testing web request utilities...")
        from helpers.web_requests import make_request
        # Test with iTunes lookup
        response = make_request("https://itunes.apple.com/lookup", params={"id": "284815942"}, timeout=5)
        if response.status_code == 200:
            print("  ✅ Web request utilities working")
            tests_passed += 1
        else:
            print(f"  ❌ Web request failed: {response.status_code}")
        
        # Test 5: Data validation
        print("5/6 Testing data validation...")
        from helpers.data_validation import validate_track_id, ValidationError
        try:
            valid_id = validate_track_id("284815942")
            print("  ✅ Data validation working")
            tests_passed += 1
        except ValidationError:
            print("  ❌ Data validation failed")
        
        # Test 6: Output directory creation
        print("6/6 Testing output directory creation...")
        import os
        os.makedirs("results", exist_ok=True)
        if os.path.exists("results"):
            print("  ✅ Output directory creation working")
            tests_passed += 1
        else:
            print("  ❌ Failed to create output directory")
            
    except Exception as e:
        logger.error(f"Test failed: {e}")
        print(f"  ❌ Test failed with error: {e}")
    
    # Summary
    print(f"\\n📊 Test Results: {tests_passed}/{total_tests} tests passed")
    
    if tests_passed == total_tests:
        print("🎉 All systems working! Ready to run full analysis.")
        print("💡 Try: python cli.py analyze --countries US --limit-apps 10")
    elif tests_passed >= total_tests - 1:
        print("⚠️  Most systems working. Minor issues detected but should be functional.")
        print("💡 Try: python cli.py analyze --countries US --limit-apps 5")
    else:
        print("❌ Multiple system failures detected. Check error messages above.")
        print("💡 Review configuration and dependencies.")
        
    return tests_passed == total_tests

def _get_output_path(base_path, prefix, output_dir, overwrite):
    """Generate collision-free output path with timestamp if needed"""
    if overwrite:
        return base_path
    
    # Parse the base filename and extension
    base_name, ext = os.path.splitext(base_path)
    if not ext:
        ext = '.csv'
    
    # Add timestamp to prevent collisions
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if prefix:
        filename = f"{prefix}_{base_name}_{timestamp}{ext}"
    else:
        filename = f"{base_name}_{timestamp}{ext}"
    
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        return os.path.join(output_dir, filename)
    
    return filename

def _add_metadata_to_dataframe(df, args):
    """Add run metadata to dataframe"""
    # Add metadata as additional columns
    df['run_timestamp'] = datetime.now().isoformat()
    df['countries_analyzed'] = getattr(args, 'countries', 'N/A')
    df['charts_analyzed'] = getattr(args, 'charts', 'N/A')
    return df

def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="copycat_finder", 
        description="Copycat Finder - iOS App Store Market Analysis Pipeline\n"
                   "Find profitable app opportunities by analyzing user sentiment, market momentum, and competitive gaps.",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # Global options with detailed help
    ap.add_argument("--log-level", default="INFO", 
                   choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                   help="Logging verbosity (default: INFO). Use DEBUG for troubleshooting.")
    ap.add_argument("--log-file", 
                   help="Log file path (default: copycat_finder.log). Logs are rotated automatically.")
    
    sub = ap.add_subparsers(dest="cmd", required=True)

    # HARVEST COMMAND - Collect app data from App Store charts
    ap_harvest = sub.add_parser("harvest", 
                               help="Harvest top charts & enrich apps, store daily snapshots",
                               description="Collect app metadata and rankings from Apple App Store charts across multiple countries.")
    
    ap_harvest.add_argument("--db", default="appstore.sqlite", 
                           help="SQLite database path (default: appstore.sqlite). Creates if doesn't exist.")
    
    # COUNTRIES: Default optimized for balance of coverage vs. processing time
    ap_harvest.add_argument("--countries", 
                           type=lambda s: [x.strip().upper() for x in s.split(",") if x.strip()], 
                           default=["US", "GB", "DE", "FR", "JP"],  # Top 5 markets by revenue
                           help="Comma-separated country codes (default: US,GB,DE,FR,JP).\n"
                                "QUICK: US,GB,DE (3 countries, ~5min)\n"
                                "BALANCED: US,GB,DE,FR,JP (5 countries, ~8min)\n" 
                                "COMPREHENSIVE: US,GB,DE,FR,JP,BR,CA,AU,IN,KR (10 countries, ~15min)\n"
                                "FULL: All 20 countries (~25min, use for weekly deep analysis)")
    
    ap_harvest.add_argument("--charts", 
                           type=lambda s: [x.strip() for x in s.split(",") if x.strip()], 
                           default=["top-free", "top-paid"],
                           help="Chart types (default: top-free,top-paid).\n"
                                "FREE ONLY: top-free (faster, focuses on user growth)\n"
                                "PAID ONLY: top-paid (revenue-focused apps)\n"
                                "BOTH: top-free,top-paid (complete picture, recommended)")
    
    # SLEEP: Balance between respect for rate limits and reasonable runtime
    ap_harvest.add_argument("--sleep", type=float, default=0.2, 
                           help="Delay between API requests in seconds (default: 0.2).\n"
                                "FAST: 0.1 (risk of rate limiting, use for small datasets)\n"
                                "SAFE: 0.2 (recommended, good balance)\n"
                                "CAUTIOUS: 0.5+ (very safe, use if getting 429 errors)")
    
    ap_harvest.set_defaults(func=cmd_harvest)

    # REVIEWS COMMAND - Mine user sentiment from app reviews  
    ap_reviews = sub.add_parser("reviews", 
                               help="Fetch customer reviews for today's charted apps",
                               description="Collect and analyze user reviews to identify pain points and sentiment trends.")
    
    ap_reviews.add_argument("--db", default="appstore.sqlite", 
                           help="SQLite database path (default: appstore.sqlite).")
    
    # COUNTRIES: Smaller default for reviews (more intensive)
    ap_reviews.add_argument("--countries", 
                           type=lambda s: [x.strip().upper() for x in s.split(",") if x.strip()], 
                           default=["US", "GB", "DE"],  # Focus on English + German markets
                           help="Countries to collect reviews from (default: US,GB,DE).\n"
                                "QUICK: US (single market, ~10min)\n"
                                "BALANCED: US,GB,DE (English+German, ~20min, recommended)\n"
                                "COMPREHENSIVE: US,GB,DE,FR,JP (major markets, ~35min)")
    
    # MAX PAGES: ~150 reviews per page, balance sample size vs. processing time
    ap_reviews.add_argument("--max-pages", type=int, default=3, 
                           help="Max review pages per app/country (default: 3, ~450 reviews).\n"
                                "QUICK: 1-2 pages (~150-300 reviews, good for sentiment trends)\n"
                                "BALANCED: 3 pages (~450 reviews, recommended for statistical significance)\n"
                                "DEEP: 5-10 pages (~750-1500 reviews, use for detailed pain point analysis)")
    
    ap_reviews.add_argument("--max-reviews", type=int, default=500, 
                           help="Cap total reviews per app/country (default: 500).\n"
                                "Prevents any single app from dominating storage/processing time.")
    
    ap_reviews.add_argument("--limit-apps", type=int, default=None, 
                           help="Limit number of apps to analyze (default: all charted apps).\n"
                                "Use for testing: --limit-apps 10 processes only 10 apps.")
    
    # SLEEP: Reviews are more intensive, slightly higher default
    ap_reviews.add_argument("--sleep", type=float, default=0.3, 
                           help="Delay between requests (default: 0.3s).\n"
                                "FAST: 0.2 (use for small datasets)\n"
                                "SAFE: 0.3 (recommended)\n"
                                "CAUTIOUS: 0.5+ (if experiencing rate limits)")
    
    ap_reviews.set_defaults(func=cmd_reviews)

    # SCORE COMMAND - Generate opportunity analysis
    ap_score = sub.add_parser("score", 
                             help="Compute opportunity scores and export CSV",
                             description="Analyze collected data to identify the most promising app opportunities.")
    
    ap_score.add_argument("--db", default="appstore.sqlite", 
                         help="SQLite database path (default: appstore.sqlite).")
    
    # OUTPUT OPTIONS - Collision-free naming and flexible formats
    ap_score.add_argument("--out", default="opportunity_scores.csv", 
                         help="Base output filename (default: opportunity_scores.csv).\n"
                              "Timestamp will be added automatically unless --overwrite is used.")
    
    ap_score.add_argument("--output-prefix", 
                         help="Prefix for output files (e.g., 'daily_analysis').\n"
                              "Results in files like: daily_analysis_opportunity_scores_20240115_143052.csv")
    
    ap_score.add_argument("--output-dir", default="results",
                         help="Directory for output files (default: results).\n"
                              "Useful for organizing results: --output-dir results/2024-01/")
    
    ap_score.add_argument("--overwrite", action="store_true", 
                         help="Overwrite existing files instead of adding timestamps.\n"
                              "Use when you want consistent filenames for automation.")
    
    # FILTERING OPTIONS - Focus analysis on high-quality opportunities
    ap_score.add_argument("--min-reviews", type=int, default=10, 
                         help="Minimum review count to include app (default: 10).\n"
                              "LOOSE: 5+ reviews (include newer apps)\n"
                              "BALANCED: 10+ reviews (recommended, good signal)\n"
                              "STRICT: 50+ reviews (only well-established apps)")
    
    ap_score.add_argument("--top-n", type=int, 
                         help="Limit output to top N opportunities (default: all).\n"
                              "Use --top-n 25 for focused actionable list.\n"
                              "Use --top-n 100 for broader market overview.")
    
    # METADATA OPTIONS - Enhanced output for analysis
    ap_score.add_argument("--include-metadata", action="store_true", 
                         help="Add run parameters and timestamp to output CSV.\n"
                              "Useful for tracking analysis parameters over time.")
    
    ap_score.set_defaults(func=cmd_score)
    
    # ANALYZE COMMAND - Complete end-to-end pipeline (RECOMMENDED)
    ap_analyze = sub.add_parser("analyze", 
                               help="🚀 Complete market analysis pipeline (RECOMMENDED)",
                               description="One command to rule them all! Harvests app data, mines reviews, and generates opportunity scores.\n"
                                          "This is the easiest way to get results - just run and wait for your CSV!")
    
    ap_analyze.add_argument("--db", default="appstore.sqlite", 
                           help="SQLite database path (default: appstore.sqlite).") 
    
    # Countries - inherit from harvest defaults
    ap_analyze.add_argument("--countries", 
                           type=lambda s: [x.strip().upper() for x in s.split(",") if x.strip()], 
                           default=["US", "GB", "DE", "FR", "JP"],
                           help="Countries to analyze (default: US,GB,DE,FR,JP).\n"
                                "QUICK: US,GB,DE (~30min)\n"
                                "BALANCED: US,GB,DE,FR,JP (~45min, recommended)\n" 
                                "COMPREHENSIVE: US,GB,DE,FR,JP,BR,CA,AU,IN,KR (~90min)")
    
    # Charts - inherit from harvest defaults  
    ap_analyze.add_argument("--charts", 
                           type=lambda s: [x.strip() for x in s.split(",") if x.strip()], 
                           default=["top-free", "top-paid"],
                           help="Chart types (default: top-free,top-paid).\n"
                                "Both charts give the most complete market view.")
    
    # Review collection settings - inherit from reviews defaults
    ap_analyze.add_argument("--max-pages", type=int, default=3, 
                           help="Review pages per app (default: 3, ~450 reviews per app).\n"
                                "QUICK: 1-2 pages, BALANCED: 3 pages, DEEP: 5+ pages")
    
    ap_analyze.add_argument("--max-reviews", type=int, default=500, 
                           help="Max reviews per app/country (default: 500).")
    
    ap_analyze.add_argument("--limit-apps", type=int, default=None, 
                           help="Limit analysis to N apps for testing (default: analyze all charted apps).\n"
                                "Use --limit-apps 25 for quick testing.")
    
    # Performance settings  
    ap_analyze.add_argument("--sleep", type=float, default=0.25, 
                           help="Delay between API requests (default: 0.25s).\n"
                                "FAST: 0.2s, SAFE: 0.25s, CAUTIOUS: 0.5s+")
    
    # Output settings - inherit from score defaults
    ap_analyze.add_argument("--out", default="opportunity_analysis.csv", 
                           help="Output filename (default: opportunity_analysis.csv).\n"
                                "Timestamp added automatically unless --overwrite used.")
    
    ap_analyze.add_argument("--output-prefix", 
                           help="Prefix for output filename (e.g., 'weekly_analysis').")
    
    ap_analyze.add_argument("--output-dir", default="results",
                           help="Output directory (default: results, created if needed).")
    
    ap_analyze.add_argument("--overwrite", action="store_true", 
                           help="Overwrite existing files instead of adding timestamps.")
    
    # Analysis filters - inherit from score defaults  
    ap_analyze.add_argument("--min-reviews", type=int, default=10, 
                           help="Minimum reviews required (default: 10).\n"
                                "Filters out apps with insufficient data for reliable analysis.")
    
    ap_analyze.add_argument("--top-n", type=int, 
                           help="Output only top N opportunities (default: all).\n"
                                "Use --top-n 25 for focused actionable results.")
    
    ap_analyze.add_argument("--include-metadata", action="store_true", 
                           help="Add analysis parameters to output file.\n"
                                "Useful for tracking different analysis runs.")
    
    ap_analyze.set_defaults(func=cmd_analyze)
    
    # TEST COMMAND - Quick system verification
    ap_test = sub.add_parser("test", 
                            help="🧪 Quick system test to verify all components work",
                            description="Run a fast system test to verify database, API connectivity, "
                                       "imports, and core functionality without running a full analysis.")
    
    ap_test.add_argument("--db", default="storage/databases/appstore.sqlite", 
                        help="SQLite database path for testing (default: storage/databases/appstore.sqlite).")
    
    ap_test.set_defaults(func=cmd_test)

    args = ap.parse_args(argv)
    
    # Setup logging
    setup_logging(log_level=args.log_level, log_file=args.log_file)
    
    return args.func(args)

if __name__ == "__main__":
    sys.exit(main())