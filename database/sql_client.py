import psycopg2
import psycopg2.extras
import logging
from typing import Optional, Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SQLLocalClient:
    """
    A client class to interact with a local PostgreSQL database.
    """
    
    def __init__(self, 
                 host: str = "localhost", 
                 port: int = 5432,
                 database: str = "memory_db",
                 user: str = "postgres",
                 password: str = "password123",
                 connection_timeout: int = 30):
        """
        Initialize the SQL client connection.
        
        Args:
            host (str): The host address for the PostgreSQL server (default: localhost)
            port (int): The port number for the PostgreSQL server (default: 5432)
            database (str): The database name (default: memory_db)
            user (str): The database user (default: postgres)
            password (str): The database password
            connection_timeout (int): Connection timeout in seconds (default: 30)
        """
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.connection_timeout = connection_timeout
        self.connection = None
        self.connect()
    
    def connect(self):
        """
        Establish connection to the PostgreSQL server.
        """
        try:
            connection_params = {
                'host': self.host,
                'port': self.port,
                'database': self.database,
                'user': self.user,
                'password': self.password,
                'connect_timeout': self.connection_timeout
            }
            
            self.connection = psycopg2.connect(**connection_params)
            self.connection.autocommit = True  # Enable autocommit for convenience
            
            logger.info(f"Successfully connected to PostgreSQL server at {self.host}:{self.port}/{self.database}")
            
            # Test the connection
            self.test_connection()
            
        except psycopg2.Error as e:
            logger.error(f"Failed to connect to PostgreSQL server at {self.host}:{self.port}/{self.database}: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error connecting to database: {e}")
            raise
    
    def test_connection(self) -> bool:
        """
        Test if the connection to PostgreSQL server is working.
        
        Returns:
            bool: True if connection is successful, False otherwise
        """
        try:
            if self.connection:
                with self.connection.cursor() as cursor:
                    cursor.execute("SELECT version();")
                    version = cursor.fetchone()
                    logger.info(f"PostgreSQL version: {version[0]}")
                    logger.info("Connection test successful")
                    return True
        except psycopg2.Error as e:
            logger.error(f"Connection test failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during connection test: {e}")
            return False
    
    def get_connection(self):
        """
        Get the PostgreSQL connection instance.
        
        Returns:
            psycopg2.connection: The PostgreSQL connection instance
        """
        if self.connection is None or self.connection.closed:
            logger.warning("Connection is closed, attempting to reconnect...")
            self.connect()
        return self.connection
    
    def execute_query(self, query: str, params: Optional[tuple] = None, fetch: bool = False) -> Optional[Any]:
        """
        Execute a SQL query.
        
        Args:
            query (str): The SQL query to execute
            params (Optional[tuple]): Parameters for the query
            fetch (bool): Whether to fetch and return results
            
        Returns:
            Optional[Any]: Query results if fetch=True, None otherwise
        """
        try:
            connection = self.get_connection()
            with connection.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(query, params)
                
                if fetch:
                    if query.strip().upper().startswith('SELECT'):
                        return cursor.fetchall()
                    else:
                        return cursor.rowcount
                return cursor.rowcount
                
        except psycopg2.Error as e:
            logger.error(f"Error executing query: {e}")
            logger.error(f"Query: {query}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error executing query: {e}")
            raise
    
    def get_database_info(self) -> Dict[str, Any]:
        """
        Get information about the current database.
        
        Returns:
            Dict[str, Any]: Database information
        """
        try:
            info_query = """
            SELECT 
                current_database() as database_name,
                current_user as current_user,
                version() as version,
                current_timestamp as current_time
            """
            
            result = self.execute_query(info_query, fetch=True)
            if result:
                return dict(result[0])
            return {}
            
        except Exception as e:
            logger.error(f"Error getting database info: {e}")
            raise
    
    def close_connection(self):
        """
        Close the database connection.
        """
        try:
            if self.connection and not self.connection.closed:
                self.connection.close()
                logger.info("Database connection closed successfully")
        except Exception as e:
            logger.error(f"Error closing database connection: {e}")
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close_connection()

def initialize_sql_client(host: str = "localhost", 
                         port: int = 5432,
                         database: str = "memory_db",
                         user: str = "postgres",
                         password: str = "password123",
                         connection_timeout: int = 30) -> SQLLocalClient:
    """
    Initialize and return a SQL client instance.
    
    Args:
        host (str): The host address for the PostgreSQL server
        port (int): The port number for the PostgreSQL server
        database (str): The database name
        user (str): The database user
        password (str): The database password
        connection_timeout (int): Connection timeout in seconds
        
    Returns:
        SQLLocalClient: An initialized SQL client instance
    """
    try:
        client = SQLLocalClient(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password,
            connection_timeout=connection_timeout
        )
        return client
    except Exception as e:
        logger.error(f"Failed to initialize SQL client: {e}")
        raise 