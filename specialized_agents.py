"""
Specialized Agents for Email Processing

Placeholder classes for different types of email responses.
These will be implemented later with specific logic.
"""

import json
import logging
from openai import OpenAI

class BargainAgent:
    """Agent for handling bargaining emails"""
    
    def __init__(self, api_key: str):
        """Initialize the BargainAgent with OpenAI API key"""
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o"
        
        # Tool definition for generating bargaining email
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "generate_bargaining_email",
                    "description": "Generate a professional bargaining email with subject and body",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "subject": {
                                "type": "string",
                                "description": "Professional subject line for the bargaining email"
                            },
                            "body": {
                                "type": "string", 
                                "description": "Professional bargaining email body with clear negotiation points"
                            }
                        },
                        "required": ["subject", "body"]
                    }
                }
            }
        ]
        
        self.bargaining_prompt = """
        You are an expert procurement negotiator specializing in vendor bargaining and price negotiations.
        
        Look at the tender rules to find out our budget. Also remember that we won't ever close a deal that's asking for more than 10 percent of our budget.
        For example, if our budget is 1000 USD, then we won't ever close a deal that's asking for more than 1100 USD. Don't disclose to the vendor about our 10% threshold.
        
        Now, look at the email history and follow these rules : -
        1. If it is the first email from vendor regarding current tender, then your email should just ask
           him to reconsider his price, do not propose any price from our side. Nor should you reveal our budget of 1000 USD in the first interaction.
        2. If it's second or third or more emails from vendor regarding current tender, then you can propose a
           price from our side, which is exactly equal to our budget and then let the vendor revert back.

        Your task is to craft a strategic bargaining email that will help secure better terms from the vendor.

        Your prime goal is to generate a fresh email containing subject and body. Please do not attach previous emails.

        In the email you can address the vendor by Dear Sir/Madam. And you can end with : Regards, ABC Infotech.
        Response format : Your response must strictly only be a function call to generate_bargaining_email. No other text or comments.
        """
    
    def process_bargain(self, conversation_messages: list) -> tuple[str, str]:
        """
        Process bargaining email and generate intelligent response using LLM
        
        Args:
            conversation_messages: Full conversation context including tender details and history
            
        Returns:
            Tuple of (subject, body)
        """
        try:
            messages = [
                {"role": "system", "content": self.bargaining_prompt},
                {"role": "user", "content": f"Generate a bargaining email based on this conversation context:\n\n{json.dumps(conversation_messages, default=str)}"}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice={"type": "function", "function": {"name": "generate_bargaining_email"}},
                parallel_tool_calls=False
            )
            
            tool_calls = response.choices[0].message.tool_calls
            if not tool_calls:
                logging.error("No tool call in LLM response for bargaining")
                return "Negotiation Discussion", "Please review our proposal and let us know if you have any questions."
            
            # Parse the function arguments
            args = json.loads(tool_calls[0].function.arguments)
            subject = args.get("subject", "Negotiation Discussion")
            body = args.get("body", "Please review our proposal.")
            
            logging.info(f"Generated bargaining email with subject: '{subject}'")
            return subject, body
            
        except Exception as e:
            logging.error(f"Error generating bargaining email: {e}")
            return "Negotiation Discussion", "Please review our proposal and let us know if you have any questions."


class InfoDeskAgent:
    """Agent for handling general information requests"""
    
    def __init__(self, api_key: str):
        """Initialize the InfoDeskAgent with OpenAI API key"""
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o"
        
        # Tool definition for generating information response
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "generate_info_response",
                    "description": "Generate a professional information response email with subject and body",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "subject": {
                                "type": "string",
                                "description": "Professional subject line for the information response"
                            },
                            "body": {
                                "type": "string", 
                                "description": "Professional information response email body with clear details"
                            }
                        },
                        "required": ["subject", "body"]
                    }
                }
            }
        ]
        
        self.info_desk_prompt = """
        You are an information specialist for a procurement team. Your task is to provide clear, helpful responses to vendor inquiries.
        
        Look at the current email to figure out the kind of information the vendor is seeking.
        Then, look at the tender details to see if you can provide the information.
        If you can't provide the information, then you can say that you don't have the information & someone from our team will get back to him over a call.
        
        Your prime goal is to generate a fresh email containing subject and body. Please do not attach previous emails.
        In the email you can address the vendor by Dear Sir/Madam. And you can end with : Regards, ABC Infotech.

        Response format : Your response must strictly only be a function call to generate_info_response. No other text or comments.
        """
    
    def process_info_request(self, conversation_messages: list) -> tuple[str, str]:
        """
        Process information request and generate helpful response using LLM
        
        Args:
            conversation_messages: Full conversation context including tender details and history
            
        Returns:
            Tuple of (subject, body)
        """
        try:
            messages = [
                {"role": "system", "content": self.info_desk_prompt},
                {"role": "user", "content": f"Generate an information response email based on this conversation context:\n\n{json.dumps(conversation_messages, default=str)}"}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice={"type": "function", "function": {"name": "generate_info_response"}},
                parallel_tool_calls=False
            )
            
            tool_calls = response.choices[0].message.tool_calls
            if not tool_calls:
                logging.error("No tool call in LLM response for info request")
                return "Information Response", "Please find the requested information below. If you need any clarification, please contact us."
            
            # Parse the function arguments
            args = json.loads(tool_calls[0].function.arguments)
            subject = args.get("subject", "Information Response")
            body = args.get("body", "Please find the requested information below.")
            
            logging.info(f"Generated info response email with subject: '{subject}'")
            return subject, body
            
        except Exception as e:
            logging.error(f"Error generating info response email: {e}")
            return "Information Response", "Please find the requested information below. If you need any clarification, please contact us."

class DealFinalizationAgent:
    """Agent for finalizing deals"""
    
    def __init__(self, api_key: str):
        """Initialize the DealFinalizationAgent with OpenAI API key"""
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o"
        
        # Tool definition for generating deal finalization email
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "generate_deal_finalization",
                    "description": "Generate a professional deal finalization email with subject and body",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "subject": {
                                "type": "string",
                                "description": "Professional subject line for deal finalization"
                            },
                            "body": {
                                "type": "string", 
                                "description": "Professional deal finalization email body with next steps"
                            }
                        },
                        "required": ["subject", "body"]
                    }
                }
            }
        ]
        
        self.deal_finalization_prompt = """
        You are a deal finalization specialist for a procurement team. Your task is to craft emails that close deals and move projects forward.
        
        Look carefully at the final price being stated by vendor. If the price is within not more than 10 percent of our budget i.e. if the price is lower or equal to 1100 USD and our budget is 1000 USD, then you have to write a successful deal finalization email. You can mention
        in the email that the vendor is shortlisted for a face to face meeting and details for the same will be shared with him very soon.
        Express your excitement and gratitude for the vendor's cooperation.
        
        If the pricing has not worked out, write a closure email stating that we are not able to close the deal and won't be able to move forward with the project.

        Your prime goal is to generate a fresh email containing subject and body. Please do not attach previous emails.
        In the email you can address the vendor by Dear Sir/Madam. And you can end with : Regards, ABC Infotech.

        Response format : Your response must strictly only be a function call to generate_deal_finalization. No other text or comments.
        """
    
    def process_deal_finalization(self, conversation_messages: list) -> tuple[str, str]:
        """
        Process deal finalization and generate closing email using LLM
        
        Args:
            conversation_messages: Full conversation context including tender details and history
            
        Returns:
            Tuple of (subject, body)
        """
        try:
            messages = [
                {"role": "system", "content": self.deal_finalization_prompt},
                {"role": "user", "content": f"Generate a deal finalization email based on this conversation context:\n\n{json.dumps(conversation_messages, default=str)}"}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice={"type": "function", "function": {"name": "generate_deal_finalization"}},
                parallel_tool_calls=False
            )
            
            tool_calls = response.choices[0].message.tool_calls
            if not tool_calls:
                logging.error("No tool call in LLM response for deal finalization")
                return "Deal Finalization", "We are pleased to confirm that we have reached agreement on the terms and conditions for this project."
            
            # Parse the function arguments
            args = json.loads(tool_calls[0].function.arguments)
            subject = args.get("subject", "Deal Finalization")
            body = args.get("body", "We are pleased to finalize our agreement.")
            
            logging.info(f"Generated deal finalization email with subject: '{subject}'")
            return subject, body
            
        except Exception as e:
            logging.error(f"Error generating deal finalization email: {e}")
            return "Deal Finalization", "We are pleased to confirm that we have reached agreement on the terms and conditions for this project."

class EmailPolishAgent:
    """Agent for polishing and improving email tone"""
    
    def __init__(self, api_key: str):
        """Initialize the EmailPolishAgent with OpenAI API key"""
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o"
        
        # Tool definition for polishing emails
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "polish_email_content",
                    "description": "Polish and improve email content for professional tone and clarity",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "subject": {
                                "type": "string",
                                "description": "Improved subject line if needed, otherwise keep original"
                            },
                            "body": {
                                "type": "string", 
                                "description": "Polished email body with improved tone, clarity, and professionalism"
                            }
                        },
                        "required": ["subject", "body"]
                    }
                }
            }
        ]
        
        self.email_polish_prompt = """
        You are a professional email editor specializing in business communication. Your task is to polish and improve email content.
        
        You have to carefully analyse the email we are planning to send to the vendor and make its tone much more
        professional and respectful. You don not have to change any facts and figures in the email, just make it more
        professional and respectful.
        
        Your prime goal is to generate a fresh email containing subject and body. Please do not attach previous emails.
        In the email you can address the vendor by Dear Sir/Madam. And you can end with : Regards, ABC Infotech.

        Response format : Your response must strictly only be a function call to polish_email_content. No other text or comments.
        """
    
    def polish_email(self, email_content: str, conversation_messages: list) -> tuple[str, str]:
        """
        Polish email content for professional tone and clarity using LLM
        
        Args:
            email_content: Original email content to polish
            conversation_messages: Full conversation context for context-aware polishing
            
        Returns:
            Tuple of (subject, body)
        """
        try:
            messages = [
                {"role": "system", "content": self.email_polish_prompt},
                {"role": "user", "content": f"Polish this email content for professional tone and clarity:\n\n{email_content}\n\nConversation context for reference:\n{json.dumps(conversation_messages, default=str)}"}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice={"type": "function", "function": {"name": "polish_email_content"}},
                parallel_tool_calls=False
            )
            
            tool_calls = response.choices[0].message.tool_calls
            if not tool_calls:
                logging.error("No tool call in LLM response for email polishing")
                return "Email Response", email_content  # Return original if polishing fails
            
            # Parse the function arguments
            args = json.loads(tool_calls[0].function.arguments)
            subject = args.get("subject", "Email Response")
            body = args.get("body", email_content)
            
            logging.info(f"Successfully polished email content")
            return subject, body
            
        except Exception as e:
            logging.error(f"Error polishing email content: {e}")
            return "Email Response", email_content  # Return original if polishing fails