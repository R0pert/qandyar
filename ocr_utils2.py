import pytesseract
from PIL import Image
import io
import re

# Configure Tesseract path if needed (uncomment for Windows)
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def extract_text_from_image(image_data, language='eng'):
    """
    Extract text from image using OCR
    
    Args:
        image_data: Binary image data
        language: OCR language code (eng, fas, ara, etc.)
    
    Returns:
        Extracted text string
    """
    try:
        # Open image from binary data
        image = Image.open(io.BytesIO(image_data))
        
        # Convert to RGB if necessary
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Extract text using Tesseract
        text = pytesseract.image_to_string(image, lang=language)
        
        # Clean up the text
        text = clean_ocr_text(text)
        
        return text
    except Exception as e:
        print(f"OCR Error: {str(e)}")
        return None

def clean_ocr_text(text):
    """
    Clean and normalize OCR extracted text
    """
    if not text:
        return ""
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove special characters but keep Persian/Arabic/English
    text = re.sub(r'[^\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFFa-zA-Z0-9\s.,!?;:\-()%/\']', '', text)
    
    # Trim whitespace
    text = text.strip()
    
    return text

def detect_document_language(text):
    """
    Detect if text contains Persian/Arabic characters
    """
    if not text:
        return 'eng'
    
    # Check for Persian/Arabic characters
    persian_arabic_pattern = re.compile(r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]')
    
    if persian_arabic_pattern.search(text):
        return 'fas+ara'  # Persian + Arabic
    else:
        return 'eng'

def extract_key_info(text):
    """
    Extract key medical information from OCR text
    """
    if not text:
        return {}
    
    info = {
        'patient_name': None,
        'doctor_name': None,
        'date': None,
        'medications': [],
        'diagnosis': None,
        'lab_results': []
    }
    
    # Simple pattern matching (can be expanded)
    patterns = {
        'patient': r'(?:Patient|بیمار|مریض)[:\s]*([^\n]+)',
        'doctor': r'(?:Doctor|Physician|دکتر|پزشک)[:\s]*([^\n]+)',
        'date': r'(?:Date|تاریخ)[:\s]*([^\n]+)',
        'medication': r'(?:Medication|دارو|درمان)[:\s]*([^\n]+)',
        'diagnosis': r'(?:Diagnosis|تشخیص)[:\s]*([^\n]+)',
    }
    
    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            if key == 'medication':
                info['medications'].append(match.group(1).strip())
            else:
                info[key] = match.group(1).strip()
    
    # Look for common lab result patterns
    lab_patterns = [
        r'(?:Blood Sugar|قند خون)[:\s]*([\d.]+)',
        r'(?:Cholesterol|کلسترول)[:\s]*([\d.]+)',
        r'(?:Blood Pressure|فشار خون)[:\s]*([\d.]+)',
    ]
    
    for pattern in lab_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            info['lab_results'].append(match)
    
    return info