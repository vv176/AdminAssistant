"""
Past Year Conversation Retriever

This class retrieves email conversations between admin and a vendor from the previous year
for context when processing current vendor communications.
"""

from typing import List, Dict, Optional
from datetime import datetime
from db_accessor import DatabaseAccessor

class PastYearConversationRetriever:
    def __init__(self):
        """Initialize the PastYearConversationRetriever"""
        self.db: Optional[DatabaseAccessor] = None
    
    def get_past_year_conversations(self, vendor_email: str, current_tender_deadline: datetime) -> List[Dict]:
        """
        Get email conversations between admin and vendor from the previous year
        
        Args:
            vendor_email: Email of the vendor
            current_tender_deadline: Deadline of current tender to calculate previous year
            
        Returns:
            List of emails sorted chronologically (oldest first)
        """
        try:
            # Calculate the previous year
            previous_year = current_tender_deadline.year - 1
            
            # Get emails between admin and vendor from previous year
            query = """
            SELECT * FROM mailbox 
            WHERE (
                (from_email = %s AND to_email = 'admin@abcinfotech.com') OR
                (from_email = 'admin@abcinfotech.com' AND to_email = %s)
            )
            AND EXTRACT(YEAR FROM created_at) = %s
            ORDER BY created_at ASC
            """
            
            with DatabaseAccessor() as db:
                result = db.execute_query(query, (vendor_email, vendor_email, previous_year), fetch=True)
                return result or []
                
        except Exception as e:
            print(f"Error retrieving past year conversations: {e}")
            return [] 