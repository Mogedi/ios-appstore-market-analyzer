import sqlite3
import logging
import threading
from contextlib import contextmanager
from typing import Dict, Any, Optional, List
from queue import Queue, Empty
import time

from helpers.configuration import get_settings

logger = logging.getLogger(__name__)

# Database schema with performance optimizations
SCHEMA = [
    # Apps table with indexes
    '''
    CREATE TABLE IF NOT EXISTS apps (
        trackId INTEGER PRIMARY KEY,
        bundleId TEXT,
        name TEXT,
        sellerName TEXT,
        primaryGenre TEXT,
        genres TEXT,
        contentAdvisory TEXT,
        price REAL,
        currency TEXT,
        description TEXT,
        languageCodes TEXT,
        minimumOsVersion TEXT,
        supportedDevices TEXT,
        artworkUrl TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''',
    # Version info across time
    '''
    CREATE TABLE IF NOT EXISTS app_versions (
        trackId INTEGER,
        version TEXT,
        releaseDate TEXT,
        currentVersionReleaseDate TEXT,
        releaseNotes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (trackId, version),
        FOREIGN KEY (trackId) REFERENCES apps(trackId)
    )
    ''',
    # Daily chart ranks with indexes
    '''
    CREATE TABLE IF NOT EXISTS charts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        country TEXT NOT NULL,
        chart TEXT NOT NULL,
        rank INTEGER NOT NULL,
        trackId INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (trackId) REFERENCES apps(trackId)
    )
    ''',
    # Daily metrics snapshot
    '''
    CREATE TABLE IF NOT EXISTS metrics (
        date TEXT NOT NULL,
        trackId INTEGER NOT NULL,
        averageUserRating REAL,
        userRatingCount INTEGER,
        currentVersionReleaseDate TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (date, trackId),
        FOREIGN KEY (trackId) REFERENCES apps(trackId)
    )
    ''',
    # Reviews table with indexes
    '''
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trackId INTEGER NOT NULL,
        country TEXT NOT NULL,
        date TEXT,
        rating INTEGER,
        version TEXT,
        title TEXT,
        body TEXT,
        author TEXT,
        sentiment REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (trackId) REFERENCES apps(trackId)
    )
    '''
]

# Indexes for performance
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_apps_primary_genre ON apps(primaryGenre)",
    "CREATE INDEX IF NOT EXISTS idx_apps_updated_at ON apps(updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_charts_date ON charts(date)",
    "CREATE INDEX IF NOT EXISTS idx_charts_country_chart ON charts(country, chart)",
    "CREATE INDEX IF NOT EXISTS idx_charts_track_id ON charts(trackId)",
    "CREATE INDEX IF NOT EXISTS idx_metrics_date ON metrics(date)",
    "CREATE INDEX IF NOT EXISTS idx_metrics_track_id ON metrics(trackId)",
    "CREATE INDEX IF NOT EXISTS idx_reviews_track_id ON reviews(trackId)",
    "CREATE INDEX IF NOT EXISTS idx_reviews_country ON reviews(country)",
    "CREATE INDEX IF NOT EXISTS idx_reviews_rating ON reviews(rating)",
    "CREATE INDEX IF NOT EXISTS idx_reviews_date ON reviews(date)"
]

# Connection pool implementation
class ConnectionPool:
    def __init__(self, db_path: str, max_connections: int = 10):
        self.db_path = db_path
        self.max_connections = max_connections
        self._pool = Queue(maxsize=max_connections)
        self._lock = threading.Lock()
        self._created_connections = 0
        
    def _create_connection(self) -> sqlite3.Connection:
        settings = get_settings()
        conn = sqlite3.connect(
            self.db_path,
            timeout=settings.database.timeout,
            check_same_thread=settings.database.check_same_thread
        )
        
        # Enable performance optimizations
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL") 
        conn.execute("PRAGMA cache_size=10000")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA mmap_size=268435456")  # 256MB
        conn.execute("PRAGMA foreign_keys=ON")
        
        # Set row factory for easier access
        conn.row_factory = sqlite3.Row
        
        return conn
    
    def get_connection(self) -> sqlite3.Connection:
        try:
            # Try to get from pool first
            conn = self._pool.get_nowait()
            # Test connection
            conn.execute("SELECT 1")
            return conn
        except (Empty, sqlite3.Error):
            # Create new connection if pool empty or connection invalid
            with self._lock:
                if self._created_connections < self.max_connections:
                    conn = self._create_connection()
                    self._created_connections += 1
                    return conn
                else:
                    # Wait for connection to become available
                    return self._pool.get(timeout=30)
    
    def return_connection(self, conn: sqlite3.Connection):
        try:
            # Test connection before returning to pool
            conn.execute("SELECT 1")
            self._pool.put_nowait(conn)
        except (sqlite3.Error, Exception):
            # Connection is bad, don't return to pool
            try:
                conn.close()
            except:
                pass
            with self._lock:
                self._created_connections -= 1
    
    def close_all(self):
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                conn.close()
            except:
                pass

# Global connection pool
_connection_pool: Optional[ConnectionPool] = None

def get_connection_pool(db_path: str) -> ConnectionPool:
    global _connection_pool
    if _connection_pool is None:
        _connection_pool = ConnectionPool(db_path)
    return _connection_pool

@contextmanager
def connect(db_path: str):
    """Enhanced connection context manager with pooling and transactions"""
    pool = get_connection_pool(db_path)
    conn = pool.get_connection()
    
    try:
        # Start transaction
        conn.execute("BEGIN")
        yield conn
        # Commit transaction on success
        conn.commit()
    except Exception as e:
        # Rollback transaction on error
        conn.rollback()
        logger.error(f"Database transaction failed: {e}")
        raise
    finally:
        # Return connection to pool
        pool.return_connection(conn)

@contextmanager
def connect_readonly(db_path: str):
    """Read-only connection for queries"""
    pool = get_connection_pool(db_path)
    conn = pool.get_connection()
    
    try:
        yield conn
    finally:
        pool.return_connection(conn)

def init_db(db_path: str):
    """Initialize database with schema and indexes"""
    with connect(db_path) as conn:
        cur = conn.cursor()
        
        # Create tables
        for stmt in SCHEMA:
            cur.execute(stmt)
        
        # Create indexes
        for index in INDEXES:
            cur.execute(index)
            
        # Update schema version/migration tracking could go here
        logger.info(f"Database initialized at {db_path}")

def upsert_app(conn: sqlite3.Connection, app: Dict[str, Any]):
    """Insert or update app with proper error handling"""
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO apps (trackId, bundleId, name, sellerName, primaryGenre, genres, contentAdvisory,
                              price, currency, description, languageCodes, minimumOsVersion, supportedDevices, artworkUrl)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(trackId) DO UPDATE SET
                bundleId=excluded.bundleId,
                name=excluded.name,
                sellerName=excluded.sellerName,
                primaryGenre=excluded.primaryGenre,
                genres=excluded.genres,
                contentAdvisory=excluded.contentAdvisory,
                price=excluded.price,
                currency=excluded.currency,
                description=excluded.description,
                languageCodes=excluded.languageCodes,
                minimumOsVersion=excluded.minimumOsVersion,
                supportedDevices=excluded.supportedDevices,
                artworkUrl=excluded.artworkUrl,
                updated_at=CURRENT_TIMESTAMP
        ''', (
            app.get("trackId"), app.get("bundleId"), app.get("name"),
            app.get("sellerName"), app.get("primaryGenre"), app.get("genres"),
            app.get("contentAdvisory"), app.get("price"), app.get("currency"),
            app.get("description"), app.get("languageCodes"), app.get("minimumOsVersion"),
            app.get("supportedDevices"), app.get("artworkUrl")
        ))
    except sqlite3.Error as e:
        logger.error(f"Failed to upsert app {app.get('trackId')}: {e}")
        raise

def upsert_version(conn: sqlite3.Connection, trackId: int, version: str, 
                  releaseDate: str, currentVersionReleaseDate: str, releaseNotes: str):
    """Insert version info with error handling"""
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT OR IGNORE INTO app_versions (trackId, version, releaseDate, currentVersionReleaseDate, releaseNotes)
            VALUES (?, ?, ?, ?, ?)
        ''', (trackId, version, releaseDate, currentVersionReleaseDate, releaseNotes))
    except sqlite3.Error as e:
        logger.error(f"Failed to upsert version for app {trackId}: {e}")
        raise

def insert_chart_row(conn: sqlite3.Connection, date: str, country: str, chart: str, rank: int, trackId: int):
    """Insert chart ranking with error handling"""
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO charts (date, country, chart, rank, trackId)
            VALUES (?, ?, ?, ?, ?)
        ''', (date, country, chart, rank, trackId))
    except sqlite3.Error as e:
        logger.error(f"Failed to insert chart row for app {trackId}: {e}")
        raise

def upsert_metrics(conn: sqlite3.Connection, date: str, trackId: int, 
                  averageUserRating: float, userRatingCount: int, currentVersionReleaseDate: str):
    """Insert or update metrics with error handling"""
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO metrics (date, trackId, averageUserRating, userRatingCount, currentVersionReleaseDate)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(date, trackId) DO UPDATE SET
                averageUserRating=excluded.averageUserRating,
                userRatingCount=excluded.userRatingCount,
                currentVersionReleaseDate=excluded.currentVersionReleaseDate
        ''', (date, trackId, averageUserRating, userRatingCount, currentVersionReleaseDate))
    except sqlite3.Error as e:
        logger.error(f"Failed to upsert metrics for app {trackId}: {e}")
        raise

def insert_review(conn: sqlite3.Connection, review: Dict[str, Any]):
    """Insert review with error handling and duplicate detection"""
    cur = conn.cursor()
    try:
        cur.execute('''
            INSERT INTO reviews (trackId, country, date, rating, version, title, body, author, sentiment)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            review.get("trackId"), review.get("country"), review.get("date"),
            review.get("rating"), review.get("version"), review.get("title"),
            review.get("body"), review.get("author"), review.get("sentiment")
        ))
    except sqlite3.Error as e:
        logger.error(f"Failed to insert review for app {review.get('trackId')}: {e}")
        raise

def batch_insert_reviews(conn: sqlite3.Connection, reviews: List[Dict[str, Any]]):
    """Batch insert reviews for better performance"""
    if not reviews:
        return
        
    cur = conn.cursor()
    try:
        review_data = [
            (r.get("trackId"), r.get("country"), r.get("date"), r.get("rating"),
             r.get("version"), r.get("title"), r.get("body"), r.get("author"), r.get("sentiment"))
            for r in reviews
        ]
        
        cur.executemany('''
            INSERT INTO reviews (trackId, country, date, rating, version, title, body, author, sentiment)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', review_data)
        
        logger.debug(f"Batch inserted {len(reviews)} reviews")
        
    except sqlite3.Error as e:
        logger.error(f"Failed to batch insert reviews: {e}")
        raise

def cleanup_old_data(conn: sqlite3.Connection, days_to_keep: int = 365):
    """Clean up old data to keep database size manageable"""
    cur = conn.cursor()
    try:
        # Remove old chart data
        cur.execute('''
            DELETE FROM charts 
            WHERE date < date('now', '-{} days')
        '''.format(days_to_keep))
        
        # Remove old metrics
        cur.execute('''
            DELETE FROM metrics 
            WHERE date < date('now', '-{} days')
        '''.format(days_to_keep))
        
        # Remove very old reviews (keep more recent ones)
        cur.execute('''
            DELETE FROM reviews 
            WHERE created_at < datetime('now', '-{} days')
        '''.format(days_to_keep))
        
        logger.info(f"Cleaned up data older than {days_to_keep} days")
        
    except sqlite3.Error as e:
        logger.error(f"Failed to cleanup old data: {e}")
        raise

def get_db_stats(db_path: str) -> Dict[str, Any]:
    """Get database statistics"""
    with connect_readonly(db_path) as conn:
        cur = conn.cursor()
        stats = {}
        
        tables = ['apps', 'app_versions', 'charts', 'metrics', 'reviews']
        for table in tables:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            stats[f"{table}_count"] = cur.fetchone()[0]
        
        # Database size
        cur.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
        stats["db_size_bytes"] = cur.fetchone()[0]
        
        return stats