"""
Reply Agent

This class extracts subject and body from email strings using LLM function calling.
"""

import json
import logging
from typing import Tuple, Optional
from openai import OpenAI

class ReplyAgent:
    def __init__(self, api_key: str):
        """Initialize the ReplyAgent with OpenAI API key"""
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o"
        
        # Tool definition for extracting email parts
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "extract_email_parts",
                    "description": "Extract subject and body from email string",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "subject": {
                                "type": "string",
                                "description": "The subject line of the email"
                            },
                            "body": {
                                "type": "string", 
                                "description": "The body content of the email"
                            }
                        },
                        "required": ["subject", "body"]
                    }
                }
            }
        ]
        
        self.system_prompt = """
        You are an email parser. Extract the subject and body from the given email string.
        The email string follows this format:
        
        subject: [subject text]
        
        [body content]
        
        Your prime goal is to generate a fresh email containing subject and body. Please do not attach previous emails.

        You must call the extract_email_parts function with the extracted subject and body.

        Response format : Your response must strictly only be a function call to extract_email_parts. No other text or comments.
        """
    
    def extract_email_parts(self, email_string: str) -> Tuple[str, str]:
        """
        Extract subject and body from email string using LLM
        
        Args:
            email_string: Raw email string from specialized agent
            
        Returns:
            Tuple of (subject, body)
        """
        try:
            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": f"Parse this email:\n\n{email_string}"}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice={"type": "function", "function": {"name": "extract_email_parts"}},
                parallel_tool_calls=False
            )
            
            tool_calls = response.choices[0].message.tool_calls
            if not tool_calls:
                logging.error("No tool call in LLM response")
                return "No Subject", email_string
            
            # Parse the function arguments
            args = json.loads(tool_calls[0].function.arguments)
            subject = args.get("subject", "No Subject")
            body = args.get("body", email_string)
            
            logging.info(f"Successfully extracted subject: '{subject}' and body length: {len(body)}")
            return subject, body
            
        except Exception as e:
            logging.error(f"Error extracting email parts: {e}")
            # Fallback: return email string as body with default subject
            return "Email Response", email_string 