"""
Main Planner Agent

This agent continuously polls the mailbox table for new emails and marks them as "read"
if they were created after the latest tender announcement.
"""

import asyncio
import logging
import signal
import sys
import json
import os
from typing import Optional, List, Dict, Any
from datetime import datetime

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

from db_accessor import DatabaseAccessor
from email_sender import EmailSender
from past_year_conversation_retriever import PastYearConversationRetriever
from specialized_agents import BargainAgent, InfoDeskAgent, DealFinalizationAgent, EmailPolishAgent
from openai import OpenAI
from reply_agent import ReplyAgent

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# OpenAI configuration
OPENAI_MODEL = "gpt-4o"
OPENAI_API_KEY = None  # Will be loaded from environment

# Tool definitions for LLM
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "ignore",
            "description": "Call this if the current email timestamp is greater than tender deadline",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_past_year_conversation",
            "description": "Call this if you need to look back at last year's communication with this vendor",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "bargain",
            "description": "Call this if you need to craft a bargaining response",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_to_info_desk",
            "description": "Call this if the vendor is seeking general information",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "finalise_deal",
            "description": "Call this if the agreed upon amount makes sense and deal should be finalized",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "polishEmail",
            "description": "Call this if the email crafted by specialized agent needs polishing for professional tone",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "reply",
            "description": "Call this when ready to send the final email response",
            "parameters": {"type": "object", "properties": {}, "required": []}
        }
    }
]

SYSTEM_PROMPT = """
You are an email processing assistant for a procurement team. Your job is to analyze vendor emails and determine the appropriate action.
You have to analyse the tender details and vendor email history to determine the appropriate action.

IMPORTANT: For deadline comparison, you must carefully compare the email's created_at timestamp with the tender's deadline timestamp.
- If email.created_at < tender.deadline: The email is BEFORE the deadline (process normally)
- If email.created_at > tender.deadline: The email is AFTER the deadline (call ignore function)

You MUST respond with function calls only. Available functions are listed below. You can use the below
mentioned guidelines to determine when to call which function:
- ignore: ONLY if the created_at time of email > tender deadline, then call this function.
- fetch_past_year_conversation: if the current email from a vendor refers to some communication that 
happened last year, then call this function to fetch last year's conversations.
- bargain: If the vendor is talking about price in his email, then You must look at the tender rules to 
find out our budget. Also remember that we won't ever close a deal that's asking for more than 10 percent of our budget.
For example, if our budget is 1000 USD, then we won't ever close a deal that's asking for more than 1100 USD.
This information is for our internal use only. You must not tell the vendor about this.
If vendor's price is even higher than 10 percent of our budget, then you can call this function. Do not
call this function if vendor has stated that he can't lower his price. Call this function only if vendor's price
in current email is higher than 10 percent of our budget but lower than or equal to what he stated in previous emails.
- send_to_info_desk: If there are some general info requests, then call this function.
- finalise_deal: Look at the price mentioned by vendor in his email. If it's within 10 percent of our budget, then call this function.
For example, if our budget is 1000 USD, and vendor's price is lesser than or equal to 1100 USD, then call this function.
Also, if vendor has stated that he can't lower his price, then you can call this function.
- polishEmail: Remember that we are a professional procurement team and we must maintain a professional tone in our emails. If the 
current reply-email created by us needs some polishing, then call this function.
- reply: when you realise we are finally ready to send the response email, then call this function.

Analyze the context carefully and choose the most appropriate action.
Response format : Your response must strictly only be a function call to one of the available functions i.e. ignore, fetch_past_year_conversation, bargain, send_to_info_desk, finalise_deal, polishEmail, reply. No other text or comments.
"""

class MainPlannerAgent:
    def __init__(self):
        """Initialize the MainPlannerAgent"""
        self.db: Optional[DatabaseAccessor] = None
        self.running = True
        self.poll_interval = 5  # seconds
        
        # Initialize OpenAI client
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
        self.openai_client = OpenAI(api_key=api_key)
        
        # Initialize specialized agents
        self.bargain_agent = BargainAgent(api_key)
        self.info_desk_agent = InfoDeskAgent(api_key)
        self.deal_finalization_agent = DealFinalizationAgent(api_key)
        self.email_polish_agent = EmailPolishAgent(api_key)
        
        # Initialize conversation retriever
        self.conversation_retriever = PastYearConversationRetriever()
        
        # Initialize reply agent
        self.reply_agent = ReplyAgent(api_key)
        
    async def start(self):
        """Start the main planner agent"""
        try:
            # Initialize database connection
            self.db = DatabaseAccessor()
            if not self.db.connect():
                logging.error("Failed to connect to database")
                return
            
            logging.info("MainPlannerAgent started successfully")
            logging.info(f"Polling every {self.poll_interval} seconds")
            
            # Set up signal handlers for graceful shutdown
            signal.signal(signal.SIGINT, self._signal_handler)
            signal.signal(signal.SIGTERM, self._signal_handler)
            
            # Start the main polling loop
            while self.running:
                try:
                    await self._poll_and_process_emails()
                except Exception as e:
                    logging.error(f"Error in polling loop: {e}")
                
                # Wait before next poll
                if self.running:
                    await asyncio.sleep(self.poll_interval)
                    
        except Exception as e:
            logging.error(f"Fatal error in MainPlannerAgent: {e}")
        finally:
            await self._cleanup()
    
    async def _poll_and_process_emails(self):
        """Poll for new emails and process them"""
        try:
            # Get the latest tender's created_at time
            latest_tender = self.db.get_latest_tender()
            if not latest_tender:
                logging.info("No tenders found, skipping email processing")
                return
            
            tender_created_at = latest_tender['created_at']
            logging.info(f"Processing emails created after: {tender_created_at}")
            
            # Find pending emails created after the latest tender
            pending_emails = self.db.get_mails_by_status("pending")
            if not pending_emails:
                logging.info("No pending emails found")
                return
            
            # Filter emails created after the tender
            emails_to_mark = []
            for email in pending_emails:
                # Only process emails that are:
                # 1. Created after the tender
                # 2. NOT from admin@abcinfotech.com (i.e., incoming emails from others)
                if (email['created_at'] >= tender_created_at and 
                    email.get('from_email') != 'admin@abcinfotech.com'):
                    emails_to_mark.append(email)
            
            if not emails_to_mark:
                logging.info("No pending emails found after latest tender")
                return
            
            # Mark emails as read
            marked_count = 0
            for email in emails_to_mark:
                try:
                    success = self.db.update_mail_status(email['id'], "read")
                    if success:
                        marked_count += 1
                        logging.info(f"Marked email {email['id']} as read")
                    else:
                        logging.warning(f"Failed to mark email {email['id']} as read")
                except Exception as e:
                    logging.error(f"Error marking email {email['id']} as read: {e}")
            
            logging.info(f"Successfully marked {marked_count} emails as read")
            
            # Process each marked email with LLM
            for email in emails_to_mark:
                await self._process_email_with_llm(email, latest_tender)
            
        except Exception as e:
            logging.error(f"Error in _poll_and_process_emails: {e}")
    
    async def _process_email_with_llm(self, email: Dict, tender: Dict):
        """Process a single email with LLM integration"""
        try:
            vendor_email = email.get('from_email')
            if not vendor_email:
                logging.warning(f"Email {email['id']} has no from_email")
                return
            
            logging.info(f"Processing email {email['id']} from {vendor_email}")
            
            # Get all emails from this vendor since tender release
            vendor_emails = self.db.get_vendor_emails_since_tender(vendor_email, tender['created_at'])
            
            # Initialize conversation context as simple message list
            conversation_messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"""
Tender Details: {json.dumps(tender, default=str)}

Current Email: {json.dumps(email, default=str)}

Email History: {json.dumps(vendor_emails, default=str)}

DEADLINE CHECK: 
- Email received at: {email['created_at']}
- Tender deadline: {tender['deadline']}
- Is email before deadline? {'YES' if email['created_at'] < tender['deadline'] else 'NO'}

Please analyze the deadline first before making any other decisions.
"""}
            ]
            
            # Main conversation loop
            iteration = 0
            
            while True:
                iteration += 1
                logging.info(f"LLM iteration {iteration} for email {email['id']}")
                
                # Call OpenAI with current conversation context
                try:
                    response = await self._call_openai(conversation_messages)
                    
                    # Parse tool calls - ensure only one tool call
                    tool_calls = response.get('tool_calls', [])
                    if not tool_calls:
                        logging.warning("No tool calls in LLM response")
                        break
                    
                    if len(tool_calls) > 1:
                        logging.warning(f"LLM made {len(tool_calls)} tool calls, using only the first one")
                    
                    # Process the first (and only) tool call
                    tool_call = tool_calls[0]
                    function_name = tool_call['function']['name']
                    
                    # Add assistant message with full tool call JSON
                    conversation_messages.append({
                        "role": "assistant", 
                        "content": json.dumps(tool_call, default=str)
                    })
                    
                    logging.info(f"Processing tool call: {function_name}")
                    
                    # Handle different function calls
                    if function_name == "ignore":
                        logging.info(f"Ignoring email {email['id']} - past deadline")
                        return
                        
                    elif function_name == "fetch_past_year_conversation":
                        past_emails = self.conversation_retriever.get_past_year_conversations(
                            vendor_email, tender['deadline']
                        )
                        result_text = f"Retrieved {len(past_emails)} past year emails between admin and {vendor_email} from year {tender['deadline'].year - 1}"
                        
                        # Pretty print the information
                        print(f"\n{'='*60}")
                        print(f"FUNCTION CALL: {function_name.upper()}")
                        print(f"{'='*60}")
                        print(f"Vendor: {vendor_email}")
                        print(f"Past Year: {tender['deadline'].year - 1}")
                        print(f"Emails Found: {len(past_emails)}")
                        print(f"{'='*60}")
                        
                        if past_emails:
                            print("PAST YEAR EMAILS:")
                            for i, email in enumerate(past_emails, 1):
                                print(f"\n{i}. Email ID: {email.get('id', 'N/A')}")
                                print(f"   From: {email.get('from_email', 'N/A')}")
                                print(f"   To: {email.get('to_email', 'N/A')}")
                                print(f"   Subject: {email.get('subject', 'N/A')}")
                                print(f"   Date: {email.get('created_at', 'N/A')}")
                                print(f"   Status: {email.get('status', 'N/A')}")
                                print(f"   Body Preview: {email.get('body', 'N/A')[:100]}...")
                        else:
                            print("No past year emails found.")
                        
                        print(f"{'='*60}\n")
                        
                        conversation_messages.append({
                            "role": "user", 
                            "content": result_text
                        })
                        
                    elif function_name == "bargain":
                        subject, body = self.bargain_agent.process_bargain(conversation_messages)
                        response_text = f"subject: {subject}\n\n{body}"
                        
                        # Pretty print the information
                        print(f"\n{'='*60}")
                        print(f"FUNCTION CALL: {function_name.upper()}")
                        print(f"{'='*60}")
                        print(f"Subject: {subject}")
                        print(f"Body: {body}")
                        print(f"{'='*60}\n")
                        
                        conversation_messages.append({
                            "role": "user", 
                            "content": response_text
                        })
                        
                    elif function_name == "send_to_info_desk":
                        subject, body = self.info_desk_agent.process_info_request(conversation_messages)
                        response_text = f"subject: {subject}\n\n{body}"
                        
                        # Pretty print the information
                        print(f"\n{'='*60}")
                        print(f"FUNCTION CALL: {function_name.upper()}")
                        print(f"{'='*60}")
                        print(f"Subject: {subject}")
                        print(f"Body: {body}")
                        print(f"{'='*60}\n")
                        
                        conversation_messages.append({
                            "role": "user", 
                            "content": response_text
                        })
                        
                    elif function_name == "finalise_deal":
                        subject, body = self.deal_finalization_agent.process_deal_finalization(conversation_messages)
                        response_text = f"subject: {subject}\n\n{body}"
                        
                        # Pretty print the information
                        print(f"\n{'='*60}")
                        print(f"FUNCTION CALL: {function_name.upper()}")
                        print(f"{'='*60}")
                        print(f"Subject: {subject}")
                        print(f"Body: {body}")
                        print(f"{'='*60}\n")
                        
                        conversation_messages.append({
                            "role": "user", 
                            "content": response_text
                        })
                        
                    elif function_name == "polishEmail":
                        # Get the last user message to polish
                        if len(conversation_messages) > 1:
                            last_user_message = None
                            for msg in reversed(conversation_messages):
                                if msg['role'] == 'user':
                                    last_user_message = msg['content']
                                    break
                            
                            if last_user_message:
                                subject, body = self.email_polish_agent.polish_email(last_user_message, conversation_messages)
                                response_text = f"subject: {subject}\n\n{body}"
                                
                                # Pretty print the information
                                print(f"\n{'='*60}")
                                print(f"FUNCTION CALL: {function_name.upper()}")
                                print(f"{'='*60}")
                                print(f"Original Email: {last_user_message}")
                                print(f"Polished Subject: {subject}")
                                print(f"Polished Body: {body}")
                                print(f"{'='*60}\n")
                                
                                conversation_messages.append({
                                    "role": "user", 
                                    "content": response_text
                                })
                        
                    elif function_name == "reply":
                        # Get the last user message as the final response
                        final_response = self._get_final_response_from_messages(conversation_messages)
                        
                        # Extract subject and body using ReplyAgent
                        subject, body = self.reply_agent.extract_email_parts(final_response)
                        
                        # Pretty print the information
                        print(f"\n{'='*60}")
                        print(f"FUNCTION CALL: {function_name.upper()}")
                        print(f"{'='*60}")
                        print(f"Final Response: {final_response}")
                        print(f"Extracted Subject: {subject}")
                        print(f"Extracted Body: {body}")
                        print(f"{'='*60}\n")
                        
                        # Send email directly using EmailSender
                        email_sender = EmailSender()
                        await email_sender.send_email(
                            to_email=vendor_email,
                            from_email="admin@abcinfotech.com",
                            subject=subject,
                            body=body
                        )
                        
                        logging.info(f"Sent response to {vendor_email} for email {email['id']}")
                        return
                        
                    else:
                        logging.warning(f"Unknown function: {function_name}")
                        conversation_messages.append({
                            "role": "user", 
                            "content": f"Unknown function called: {function_name}"
                        })
                        
                except Exception as e:
                    logging.error(f"Error calling OpenAI: {e}")
                    break
            
        except Exception as e:
            logging.error(f"Error processing email {email['id']} with LLM: {e}")
    
    def _get_final_response_from_messages(self, conversation_messages: List[Dict]) -> str:
        """Extract the final response from conversation messages"""
        # Get the last user message that contains the response
        for msg in reversed(conversation_messages):
            if msg['role'] == 'user':
                return msg['content']
        
        return "Default response - please review manually"
    
    async def _call_openai(self, messages: List[Dict]) -> Dict:
        """Call OpenAI API with retry logic"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = self.openai_client.chat.completions.create(
                    model=OPENAI_MODEL,
                    messages=messages,
                    tools=TOOLS,
                    tool_choice="required",
                    parallel_tool_calls=False
                )
                
                message = response.choices[0].message
                return {
                    'content': message.content,
                    'tool_calls': [
                        {
                            'function': {
                                'name': tc.function.name,
                                'arguments': tc.function.arguments
                            }
                        } for tc in (message.tool_calls or [])
                    ]
                }
                
            except Exception as e:
                if attempt == max_retries - 1:
                    raise e
                logging.warning(f"OpenAI attempt {attempt + 1} failed, retrying...")
                await asyncio.sleep(1)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logging.info(f"Received signal {signum}, shutting down gracefully...")
        self.running = False
    
    async def _cleanup(self):
        """Clean up resources before shutdown"""
        try:
            if self.db:
                self.db.disconnect()
                logging.info("Database connection closed")
        except Exception as e:
            logging.error(f"Error during cleanup: {e}")
        
        logging.info("MainPlannerAgent shutdown complete")

async def main():
    """Main entry point"""
    agent = MainPlannerAgent()
    await agent.start()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Process interrupted by user")
    except Exception as e:
        logging.error(f"Unexpected error: {e}")
        sys.exit(1)
