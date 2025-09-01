#!/usr/bin/env python3
"""
Vendor Email Helper

A simple script to help vendors send emails to admin for testing purposes.
This simulates vendors sending emails without having to manually insert into the database.
"""

import sys
import os
from datetime import datetime
from db_accessor import DatabaseAccessor

def send_vendor_email(from_email: str, subject: str, body: str, to_email: str = "admin@abcinfotech.com"):
    """
    Send an email from a vendor to admin
    
    Args:
        from_email (str): Vendor's email address
        subject (str): Email subject
        body (str): Email body content
        to_email (str): Recipient email (defaults to admin@abcinfotech.com)
    """
    try:
        with DatabaseAccessor() as db:
            # Create the email in the mailbox
            mail_id = db.create_mail(
                to_email=to_email,
                from_email=from_email,
                subject=subject,
                body=body,
                status="pending"
            )
            
            if mail_id:
                print(f"✅ Email sent successfully!")
            else:
                print("❌ Failed to send email")
                
    except Exception as e:
        print(f"❌ Error sending email: {e}")

def main():
    send_vendor_email("innovate@example.com", "Reg: Annual Tender", "Hey, we dont do low ball pricing, 5000 is the best i can do. I will not come below it. Take it or leave it and close.")

if __name__ == "__main__":
    main()
