import requests
import base64
import json

class OllamaClient:
    def __init__(self, base_url="http://localhost:11434"):
        self.base_url = base_url

    def is_running(self):
        """Checks if Ollama is running."""
        try:
            response = requests.get(self.base_url)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

    def get_models(self):
        """Fetches the list of available models from Ollama."""
        try:
            response = requests.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            data = response.json()
            return [model['name'] for model in data.get('models', [])]
        except requests.exceptions.RequestException as e:
            print(f"Error fetching models: {e}")
            return []

    def analyze_image(self, image_bytes, model="ministral-3:3b", prompt="Extract all text from this image exactly as it appears."):
        """
        Sends an image to Ollama for analysis.
        
        Args:
            image_bytes (bytes): The image data in bytes.
            model (str): The model to use.
            prompt (str): The prompt for the model.
            
        Returns:
            str: The generated response or an error message.
        """
        try:
            # Encode image to base64
            image_base64 = base64.b64encode(image_bytes).decode('utf-8')
            
            payload = {
                "model": model,
                "prompt": prompt,
                "system": "You are a strict OCR engine. Output ONLY the text found in the image. Do not add any explanations, introductory text, markdown formatting, or translations. If no text is found, output nothing.",
                "images": [image_base64],
                "stream": False
            }
            
            response = requests.post(f"{self.base_url}/api/generate", json=payload)
            response.raise_for_status()
            
            result = response.json()
            text = result.get('response', 'No response generated.')
            
            # Remove <think>...</think> blocks if present
            import re
            text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
            
            return text
            
        except requests.exceptions.RequestException as e:
            return f"Error communicating with Ollama: {str(e)}"
        except Exception as e:
            return f"An error occurred: {str(e)}"
