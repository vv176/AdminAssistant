# ------------------------------- EmailSender -------------------------------
from db_accessor import DatabaseAccessor
import logging

class EmailSender:

    async def send_email(self, to_email: str, from_email: str, subject: str, body: str, status: str = "pending"):
        """
        Send an email by creating a mail entry in the database
        
        Args:
            to_email: Recipient email address
            from_email: Sender email address  
            subject: Email subject
            body: Email body content
            status: Email status (default: "pending")
            
        Returns:
            int: Mail ID if successful, None if failed
        """
        try:
            # Create mail entry in database
            with DatabaseAccessor() as db:
                mail_id = db.create_mail(to_email, from_email, subject, body, status)
            
            if mail_id:
                logging.info(f"Email created successfully with ID: {mail_id}")
                return mail_id
            else:
                logging.error("Failed to create email entry in database")
                return None
                
        except Exception as e:
            logging.error(f"Error sending email: {e}")
            return None


async def main():
    """Test the EmailSender functionality"""
    # Configure logging
    logging.basicConfig(level=logging.INFO)
    
    try:
        # Create EmailSender instance
        email_sender = EmailSender()
        
        # Test sending an email
        print("Testing email sending...")
        mail_id = await email_sender.send_email(
            "recipient@example.com",
            "sender@example.com", 
            "Test Email",
            "This is a test email body content."
        )
        
        if mail_id:
            print(f"✅ Email sent successfully! Mail ID: {mail_id}")
        else:
            print("❌ Failed to send email")
            
    except Exception as e:
        print(f"❌ Error in main: {e}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

