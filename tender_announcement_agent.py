from __future__ import annotations
import os, json, argparse, asyncio, textwrap
from dataclasses import dataclass
from typing import List, Dict, Any, Optional

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

from db_accessor import DatabaseAccessor
from openai import OpenAI
from email_sender import EmailSender

OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o")

# -------------------------- DB helpers / DTOs -----------------------------
@dataclass
class Vendor:
    email: str
    name: str
    feedback: Optional[str]

async def fetch_vendors_with_latest_feedback() -> List[Vendor]:
    """Fetch all vendors with their latest feedback by year"""
    try:
        with DatabaseAccessor() as db:
            vendors_data = db.get_vendors_with_latest_feedback()
            
            vendors = []
            for data in vendors_data:
                vendor = Vendor(
                    email=data['email'],
                    name=data['name'],
                    feedback=data['feedback']
                )
                vendors.append(vendor)
            
            return vendors
            
    except Exception as e:
        print(f"Error fetching vendors with latest feedback: {e}")
        return []

# --------------------------- LLM Tool Spec -------------------------------
# We ask the model to call the function `select_vendors` returning a JSON with decisions
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "select_vendors",
            "description": "Select vendors to announce the tender to. Return a decision for each vendor (positive/negative) with a brief reason.",
            "parameters": {
                "type": "object",
                "properties": {
                    "decisions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "email": {"type": "string"},
                                "name": {"type": "string"},
                                "decision": {"type": "string", "enum": ["positive", "negative"]},
                                "reason": {"type": "string"}
                            },
                            "required": ["email", "name", "decision"]
                        }
                    }
                },
                "required": ["decisions"]
            }
        }
    }
]

SYSTEM_PROMPT = (
    "You are a procurement decision helper. Given a tender notice, rules, deadline, and a list of vendors "
    "with their latest feedback, you MUST return a function call to select_vendors. "
    "Interpret rules conservatively (safety-first). Use vendor feedback only as a signal, do not invent facts. "
    "If feedback is missing, allow but note higher uncertainty in reason. "
    "Response format : Your response must strictly only be a function call to select_vendors. No other text or comments."
)

# ----------------------- TenderAnnouncementAgent -------------------------
class TenderAnnouncementAgent:
    def __init__(self, model: str = None, api_key: str = None):
        """
        Initialize the TenderAnnouncementAgent
        
        Args:
            model: OpenAI model name (defaults to OPENAI_MODEL env var)
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
        """
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o")
        api_key = api_key or os.environ.get("OPENAI_API_KEY")
        
        if not api_key:
            raise ValueError("OpenAI API key is required. Set OPENAI_API_KEY environment variable or pass api_key parameter.")
        
        self.client = OpenAI(api_key=api_key)

    async def announceTender(self, tender_notice: str, rules: str, deadline_minutes: int) -> str:
        """
        Orchestrates the tender announcement using the LLM for vendor selection.
        Returns "Successful" on completion.
        """
        
        try:
            # Step 1: Create tender record in database
            with DatabaseAccessor() as db:
                tender_id = db.create_tender(tender_notice, rules, deadline_minutes)
                if not tender_id:
                    return "Failed to create tender record"
                print(f"Created tender with ID: {tender_id}")
            
            # Step 2: Fetch all vendors with their latest feedback
            vendors = await fetch_vendors_with_latest_feedback()
            if not vendors:
                return "No vendors found"
            
            # Step 3: Prepare vendor data for OpenAI
            vendor_payload = [
                {
                    "email": v.email,
                    "name": v.name,
                    "feedback": v.feedback or "No feedback available"
                }
                for v in vendors
            ]
            
            # Step 4: Call OpenAI with tool specification
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": (
                    f"Vendors:\n{json.dumps(vendor_payload, ensure_ascii=False)}"
                )}
            ]
            
            # Retry logic for OpenAI API
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    chat = self.client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        tools=TOOLS,
                        tool_choice={"type": "function", "function": {"name": "select_vendors"}},
                    )
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise e
                    print(f"OpenAI API attempt {attempt + 1} failed, retrying...")
                    await asyncio.sleep(1)
            
            # Step 5: Parse OpenAI's tool call response
            tool_calls = chat.choices[0].message.tool_calls
            if not tool_calls:
                return "OpenAI failed to provide vendor selection"
            
            args = tool_calls[0].function.arguments
            decisions = json.loads(args).get("decisions", [])
            
            # Step 6: Send emails to positive vendors
            email_sender = EmailSender()
            positive_count = 0
            
            for decision in decisions:
                if decision.get("decision", "").lower() == "positive":
                    await email_sender.send_email(
                        to_email=decision["email"],
                        from_email="admin@abcinfotech.com",
                        subject="NEW TENDER!!!",
                        body=tender_notice
                    )
                    positive_count += 1
            
            print(f"Sent tender announcements to {positive_count} vendors")
            return "Successful"
            
        except Exception as e:
            print(f"Error in announceTender: {e}")
            return f"Failed: {str(e)}"

    @staticmethod
    def main():
        print("================================================")
        print("Testing TenderAnnouncementAgent...")
        
        try:
            # Create agent instance
            agent = TenderAnnouncementAgent()
            
            # Test parameters
            tender_notice = "We are inviting proposals for RFP-2024-001: Cloud Infrastructure Services. This is a major project requiring expertise in AWS, Azure, and Google Cloud platforms. You have been chosen as one of the vendors to bid for this project. Please revert back with your pricing proposal. Hurry up because the deadline is 10 minutes from now."
            rules = "Vendors must have positive feedback from previous engagements and demonstrate cloud expertise. The budget is 1000 USD."
            deadline_minutes = 10  # 10 minutes from now
            
            # Call announceTender
            print("Calling announceTender...")
            result = asyncio.run(agent.announceTender(tender_notice, rules, deadline_minutes))
            print(f"Result: {result}")
            
        except Exception as e:
            print(f"Error in main: {e}")
        
        print("================================================")


if __name__ == "__main__":
    TenderAnnouncementAgent.main()
