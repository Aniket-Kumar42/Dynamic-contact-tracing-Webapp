"""MySQL connection pool and schema initialization utilities."""

from contextlib import contextmanager
from typing import Iterator, Optional

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector.pooling import MySQLConnectionPool, PooledMySQLConnection

from backend.config import Config


class DatabaseManager:
    """Manages a lazy MySQL connection pool and schema bootstrapping."""

    def __init__(self, config: Optional[Config] = None) -> None:
        self.config = config or Config()
        self._pool: Optional[MySQLConnectionPool] = None

    def _get_pool(self) -> MySQLConnectionPool:
        if self._pool is None:
            self._pool = MySQLConnectionPool(
                pool_name="contact_tracing_pool",
                pool_size=self.config.MYSQL_POOL_SIZE,
                pool_reset_session=True,
                host=self.config.MYSQL_HOST,
                port=self.config.MYSQL_PORT,
                user=self.config.MYSQL_USER,
                password=self.config.MYSQL_PASSWORD,
                database=self.config.MYSQL_DATABASE,
                charset="utf8mb4",
                use_unicode=True,
            )
        return self._pool

    @contextmanager
    def connection(self) -> Iterator[PooledMySQLConnection]:
        """Yield a pooled MySQL connection and ensure it is always closed."""
        conn = self._get_pool().get_connection()
        try:
            yield conn
        finally:
            conn.close()

    def ensure_schema(self) -> None:
        """Create the database and required tables if they do not exist yet."""
        bootstrap_conn = mysql.connector.connect(
            host=self.config.MYSQL_HOST,
            port=self.config.MYSQL_PORT,
            user=self.config.MYSQL_USER,
            password=self.config.MYSQL_PASSWORD,
            charset="utf8mb4",
            use_unicode=True,
        )
        try:
            cursor = bootstrap_conn.cursor()
            db_name = self.config.MYSQL_DATABASE
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{db_name}`")

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id VARCHAR(64) NOT NULL,
                    name VARCHAR(120) NOT NULL,
                    age INT NOT NULL,
                    location VARCHAR(150) NOT NULL DEFAULT '',
                    status ENUM('healthy', 'exposed', 'infected') NOT NULL DEFAULT 'healthy',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    PRIMARY KEY (id),
                    INDEX idx_users_status (status)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS contacts (
                    user_id VARCHAR(64) NOT NULL,
                    contact_id VARCHAR(64) NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (user_id, contact_id),
                    INDEX idx_contacts_contact_id (contact_id),
                    CONSTRAINT fk_contacts_user
                        FOREIGN KEY (user_id) REFERENCES users(id)
                        ON DELETE CASCADE ON UPDATE CASCADE,
                    CONSTRAINT fk_contacts_contact
                        FOREIGN KEY (contact_id) REFERENCES users(id)
                        ON DELETE CASCADE ON UPDATE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    recipient_id VARCHAR(64) NOT NULL,
                    sender_id VARCHAR(64) NULL,
                    message TEXT NOT NULL,
                    is_read BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_messages_recipient_created (recipient_id, created_at DESC),
                    CONSTRAINT fk_messages_recipient
                        FOREIGN KEY (recipient_id) REFERENCES users(id)
                        ON DELETE CASCADE ON UPDATE CASCADE,
                    CONSTRAINT fk_messages_sender
                        FOREIGN KEY (sender_id) REFERENCES users(id)
                        ON DELETE SET NULL ON UPDATE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
            bootstrap_conn.commit()
            cursor.close()
        finally:
            bootstrap_conn.close()


__all__ = ["DatabaseManager", "MySQLError"]
