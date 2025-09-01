import psycopg
from psycopg.rows import dict_row
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging

class DatabaseAccessor:
    def __init__(self, host="localhost", database="vivekanandvivek", user="vivekanandvivek", password="", port=5432):
        """Initialize database connection parameters"""
        self.connection_params = {
            'host': host,
            'dbname': database,
            'user': user,
            'password': password,
            'port': port
        }
        self.conn = None
        
    def connect(self):
        """Establish database connection"""
        try:
            self.conn = psycopg.connect(**self.connection_params)
            self.conn.row_factory = dict_row
            self.conn.autocommit = False
            return True
        except psycopg.Error as e:
            logging.error(f"Error connecting to database: {e}")
            return False
    
    def disconnect(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            self.conn = None
    
    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()
    
    def execute_query(self, query: str, params: tuple = None, fetch: bool = False):
        """Execute a query and optionally fetch results"""
        if not self.conn:
            raise Exception("No database connection")
        
        cursor = None
        try:
            cursor = self.conn.cursor()
            cursor.execute(query, params)
            
            if fetch:
                result = cursor.fetchall()
                return [dict(row) for row in result]
            elif "RETURNING" in query.upper():
                result = cursor.fetchone()
                self.conn.commit()
                return result['id'] if result else None
            else:
                self.conn.commit()
                return cursor.rowcount
                
        except psycopg.Error as e:
            self.conn.rollback()
            logging.error(f"Database error: {e}")
            raise
        finally:
            if cursor:
                cursor.close()
    
    # Vendor methods
    def create_vendor(self, email: str, name: str) -> bool:
        """Create a new vendor"""
        query = "INSERT INTO vendors (email, name) VALUES (%s, %s)"
        try:
            self.execute_query(query, (email, name))
            return True
        except Exception as e:
            logging.error(f"Error creating vendor: {e}")
            return False
    
    def get_vendor(self, email: str) -> Optional[Dict]:
        """Get vendor by email"""
        query = "SELECT * FROM vendors WHERE email = %s"
        try:
            result = self.execute_query(query, (email,), fetch=True)
            return result[0] if result else None
        except Exception as e:
            logging.error(f"Error getting vendor: {e}")
            return None
    
    def get_all_vendors(self) -> List[Dict]:
        """Get all vendors"""
        query = "SELECT * FROM vendors ORDER BY name"
        try:
            return self.execute_query(query, fetch=True)
        except Exception as e:
            logging.error(f"Error getting vendors: {e}")
            return []
    
    def update_vendor(self, email: str, name: str) -> bool:
        """Update vendor name"""
        query = "UPDATE vendors SET name = %s WHERE email = %s"
        try:
            rows_affected = self.execute_query(query, (name, email))
            return rows_affected > 0
        except Exception as e:
            logging.error(f"Error updating vendor: {e}")
            return False
    
    def delete_vendor(self, email: str) -> bool:
        """Delete vendor (will cascade to vendor_service_report)"""
        query = "DELETE FROM vendors WHERE email = %s"
        try:
            rows_affected = self.execute_query(query, (email,))
            return rows_affected > 0
        except Exception as e:
            logging.error(f"Error deleting vendor: {e}")
            return False
    
    # Vendor Service Report methods
    def create_vendor_service_report(self, email: str, name: str, year: int, feedback: str) -> bool:
        """Create a new vendor service report"""
        query = """
        INSERT INTO vendor_service_report (email, name, year, feedback)
        VALUES (%s, %s, %s, %s)
        """
        try:
            self.execute_query(query, (email, name, year, feedback))
            return True
        except Exception as e:
            logging.error(f"Error creating vendor service report: {e}")
            return False
    
    def get_vendor_service_reports(self, email: str = None, year: int = None) -> List[Dict]:
        """Get vendor service reports with optional filtering"""
        query = "SELECT * FROM vendor_service_report WHERE 1=1"
        params = []
        
        if email:
            query += " AND email = %s"
            params.append(email)
        
        if year:
            query += " AND year = %s"
            params.append(year)
        
        query += " ORDER BY created_at DESC"
        
        try:
            return self.execute_query(query, tuple(params), fetch=True)
        except Exception as e:
            logging.error(f"Error getting vendor service reports: {e}")
            return []
    
    def update_vendor_service_report(self, email: str, name: str, year: int, feedback: str) -> bool:
        """Update vendor service report"""
        query = """
        UPDATE vendor_service_report 
        SET name = %s, feedback = %s
        WHERE email = %s AND year = %s
        """
        try:
            rows_affected = self.execute_query(query, (name, feedback, email, year))
            return rows_affected > 0
        except Exception as e:
            logging.error(f"Error updating vendor service report: {e}")
            return False
    
    def delete_vendor_service_report(self, email: str, year: int) -> bool:
        """Delete vendor service report"""
        query = "DELETE FROM vendor_service_report WHERE email = %s AND year = %s"
        try:
            rows_affected = self.execute_query(query, (email, year))
            return rows_affected > 0
        except Exception as e:
            logging.error(f"Error deleting vendor service report: {e}")
            return False
    
    # Mailbox methods
    def create_mail(self, to_email: str, from_email: str, subject: str, body: str, status: str = "pending") -> Optional[int]:
        """Create a new mail entry and return the ID"""
        query = """
        INSERT INTO mailbox (to_email, from_email, subject, body, status)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id
        """
        try:
            return self.execute_query(query, (to_email, from_email, subject, body, status))
        except Exception as e:
            logging.error(f"Error creating mail: {e}")
            return None
    
    def get_mail(self, mail_id: int) -> Optional[Dict]:
        """Get mail by ID"""
        query = "SELECT * FROM mailbox WHERE id = %s"
        try:
            result = self.execute_query(query, (mail_id,), fetch=True)
            return result[0] if result else None
        except Exception as e:
            logging.error(f"Error getting mail: {e}")
            return None
    
    def get_mails_by_status(self, status: str) -> List[Dict]:
        """Get all mails by status"""
        query = "SELECT * FROM mailbox WHERE status = %s ORDER BY created_at DESC"
        try:
            return self.execute_query(query, (status,), fetch=True)
        except Exception as e:
            logging.error(f"Error getting mails by status: {e}")
            return []
    
    def get_mails_by_email(self, email: str, direction: str = "both") -> List[Dict]:
        """Get mails by email (to, from, or both)"""
        if direction == "to":
            query = "SELECT * FROM mailbox WHERE to_email = %s ORDER BY created_at DESC"
        elif direction == "from":
            query = "SELECT * FROM mailbox WHERE from_email = %s ORDER BY created_at DESC"
        else:
            query = """
            SELECT * FROM mailbox 
            WHERE to_email = %s OR from_email = %s 
            ORDER BY created_at DESC
            """
            return self.execute_query(query, (email, email), fetch=True)
        
        try:
            return self.execute_query(query, (email,), fetch=True)
        except Exception as e:
            logging.error(f"Error getting mails by email: {e}")
            return []
    
    def update_mail_status(self, mail_id: int, status: str) -> bool:
        """Update mail status"""
        query = "UPDATE mailbox SET status = %s WHERE id = %s"
        try:
            rows_affected = self.execute_query(query, (status, mail_id))
            return rows_affected > 0
        except Exception as e:
            logging.error(f"Error updating mail status: {e}")
            return False
    
    def delete_mail(self, mail_id: int) -> bool:
        """Delete mail by ID"""
        query = "DELETE FROM mailbox WHERE id = %s"
        try:
            rows_affected = self.execute_query(query, (mail_id,))
            return rows_affected > 0
        except Exception as e:
            logging.error(f"Error deleting mail: {e}")
            return False
    
    def get_all_mails(self, limit: int = 100) -> List[Dict]:
        """Get all mails with optional limit"""
        query = "SELECT * FROM mailbox ORDER BY created_at DESC LIMIT %s"
        try:
            return self.execute_query(query, (limit,), fetch=True)
        except Exception as e:
            logging.error(f"Error getting all mails: {e}")
            return []
    
    def get_vendors_with_latest_feedback(self) -> List[Dict]:
        """Get all vendors with their latest feedback by year"""
        query = """
        SELECT 
            v.email,
            v.name,
            vsr.year,
            vsr.feedback,
            vsr.created_at
        FROM vendors v
        LEFT JOIN LATERAL (
            SELECT year, feedback, created_at
            FROM vendor_service_report vsr2
            WHERE vsr2.email = v.email
            ORDER BY vsr2.year DESC
            LIMIT 1
        ) vsr ON true
        ORDER BY v.name
        """
        try:
            return self.execute_query(query, fetch=True)
        except Exception as e:
            logging.error(f"Error getting vendors with latest feedback: {e}")
            return []
    
    def create_tender(self, notice: str, rules: str, deadline_minutes: int) -> Optional[int]:
        """Create a new tender and return its ID"""
        query = f"""
        INSERT INTO tenders (notice, rules, deadline)
        VALUES (%s, %s, NOW() + INTERVAL '{deadline_minutes} minutes')
        RETURNING id
        """
        try:
            return self.execute_query(query, (notice, rules))
        except Exception as e:
            logging.error(f"Error creating tender: {e}")
            return None
    
    def get_latest_tender(self) -> Optional[Dict]:
        """Get the most recent tender"""
        query = "SELECT * FROM tenders ORDER BY created_at DESC LIMIT 1"
        try:
            result = self.execute_query(query, fetch=True)
            return result[0] if result else None
        except Exception as e:
            logging.error(f"Error getting latest tender: {e}")
            return None
    
    def get_vendor_emails_since_tender(self, vendor_email: str, tender_created_at: datetime) -> List[Dict]:
        """Get all emails from a vendor since tender was created"""
        query = """
        SELECT * FROM mailbox 
        WHERE from_email = %s AND created_at >= %s
        ORDER BY created_at ASC
        """
        try:
            return self.execute_query(query, (vendor_email, tender_created_at), fetch=True)
        except Exception as e:
            logging.error(f"Error getting vendor emails since tender: {e}")
            return []

# Example usage and utility functions
def test_connection():
    """Test database connection"""
    try:
        with DatabaseAccessor() as db:
            # Test vendor operations
            db.create_vendor("test@example.com", "Test Vendor")
            vendor = db.get_vendor("test@example.com")
            print(f"Created vendor: {vendor}")
            
            # Test vendor service report
            db.create_vendor_service_report("test@example.com", "Test Vendor", 2024, "Great service!")
            reports = db.get_vendor_service_reports("test@example.com")
            print(f"Service reports: {reports}")
            
            # Test mail operations
            mail_id = db.create_mail("recipient@example.com", "sender@example.com", "Test Subject", "Test body")
            print(f"Created mail with ID: {mail_id}")
            
            # Cleanup test data
            db.delete_vendor("test@example.com")
            if mail_id:
                db.delete_mail(mail_id)
            
            print("Database connection test successful!")
            return True
            
    except Exception as e:
        print(f"Database connection test failed: {e}")
        return False

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(level=logging.INFO)
    
    # Test the connection
    test_connection()
