import os, logging, json, re, requests
from typing import Dict, Any
from config import settings
logger = logging.getLogger(__name__)

class LangGraphClient:
    def __init__(self):
        self.router_url = settings.OPENAI_ROUTER_URL
        self.router_key = settings.OPENAI_ROUTER_KEY
        self.model = settings.LLM_MODEL

    def interpret_document_and_email(self, prompt_template_str: str, placeholders: Dict[str, Any]) -> Dict[str, Any]:
        prompt = prompt_template_str
        for k, v in placeholders.items():
            prompt = prompt.replace(f"{{{{{k}}}}}", str(v or ""))

        if not self.router_url or not self.router_key:
            logging.warning("Router not configured - returning dummy output")
            return {
                "documentType": "BILL",
                "requestType": "CREATION",
                "invoiceNumber": None,
                "vendorName": "Demo Vendor",
                "totalAmount": None
            }

        try:

            headers = {"Authorization": f"Bearer {self.router_key}", "Content-Type": "application/json"}
            payload = {"model": self.model, "prompt": prompt, "max_tokens": 1500}
            # NOTE: The actual OpenAIRouter endpoint path may differ. Replace as needed.
            resp = requests.post(self.router_url.rstrip('/') + '/v1/llm', json=payload, headers=headers, timeout=60)
            resp.raise_for_status()
            body = resp.json()
            text_out = body.get('output') or body.get('text') or json.dumps(body)
            m = re.search(r"\{.*\}", text_out, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
            return {"raw": text_out}
        except Exception as e:
            logger.exception('LLM call failed: %s', e)
            return {"error": str(e)}

    def clean_email_body(self, precleaned_email: str) -> str:

        try:

            # Step 1: Build payload
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": ( "You are an expert email cleaner."
                                                    "Your goal is to extract the meaningful human-written message content from an email. "
                                                    "Follow these rules strictly:\n\n"
                                                    "1. Keep the main email body exactly as written — do not rephrase or summarize.\n"
                                                    "2. Preserve paragraph spacing and line breaks.\n"
                                                    "3. If the email includes quoted previous replies (e.g., 'On Mon, John wrote:' or '-----Original Message-----'), "
                                                    "keep only the most recent relevant reply (the sender's message) and remove older quoted chains.\n"
                                                    "4. Remove all signatures and footers — these usually include names, company names, contact info, confidentiality disclaimers, or URLs at the bottom.\n"
                                                    "5. Remove all HTML tags, encoded entities, and artifacts like '&nbsp;'.\n"
                                                    "6. Return clean plain text only — no formatting, explanations, or extra notes.")},
                    {"role": "user", "content": precleaned_email}
                ],
                "max_tokens": 1500,
            }

            headers = {
                "Authorization": f"Bearer {self.router_key}",
                "Content-Type": "application/json"
            }

            # Step 2: Call OpenRouter API
            response = requests.post(self.router_url, headers=headers, json=payload)
            response.raise_for_status()

            data = response.json()

            # Step 3: Extract LLM output
            cleaned_body = data["choices"][0]["message"]["content"].strip()
            return cleaned_body

        except Exception as e:
            print(f"Error cleaning email body: {e}")
            return ""
