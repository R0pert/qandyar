import pytesseract
from PIL import Image
import io
import re

# Configure Tesseract path if needed (uncomment for Windows)
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

def extract_text_from_image(image_data, language='eng+fas+ara'):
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
        
        # Apply image preprocessing for better OCR
        image = preprocess_image(image)
        
        # Extract text using Tesseract
        text = pytesseract.image_to_string(image, lang=language)
        
        # Clean up the text
        text = clean_ocr_text(text)
        
        return text
    except Exception as e:
        print(f"OCR Error: {str(e)}")
        return None

def preprocess_image(image):
    """
    Preprocess image for better OCR results
    """
    # Convert to grayscale
    if image.mode != 'L':
        image = image.convert('L')
    
    # Optional: Add more preprocessing steps here
    # - Thresholding
    # - Noise removal
    # - Deskewing
    
    return image

def clean_ocr_text(text):
    """
    Clean and normalize OCR extracted text
    """
    if not text:
        return ""
    
    # Remove extra whitespace and normalize line breaks
    lines = text.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # Remove extra spaces
        line = re.sub(r'\s+', ' ', line)
        line = line.strip()
        
        # Skip empty lines
        if line:
            cleaned_lines.append(line)
    
    # Join with proper line breaks
    cleaned_text = '\n'.join(cleaned_lines)
    
    return cleaned_text

def detect_document_language(text):
    """
    Detect language from text for OCR processing
    Returns language code for Tesseract
    """
    if not text:
        return 'eng'
    
    # Count Persian/Arabic vs English characters
    persian_arabic_count = 0
    english_count = 0
    
    for char in text:
        # Persian/Arabic Unicode ranges
        if '\u0600' <= char <= '\u06FF' or \
           '\u0750' <= char <= '\u077F' or \
           '\u08A0' <= char <= '\u08FF' or \
           '\uFB50' <= char <= '\uFDFF' or \
           '\uFE70' <= char <= '\uFEFF':
            persian_arabic_count += 1
        # English/Latin characters
        elif 'a' <= char.lower() <= 'z':
            english_count += 1
    
    # Determine primary language
    if persian_arabic_count > english_count:
        return 'fas+ara'  # Persian + Arabic
    else:
        return 'eng'

def extract_all_text(text):
    """
    Simply return all extracted text without pattern matching
    """
    if not text:
        return {
            'full_text': '',
            'character_count': 0,
            'line_count': 0,
            'word_count': 0,
            'language': 'unknown'
        }
    
    # Basic text statistics
    lines = text.split('\n')
    words = text.split()
    
    # Detect language
    language = detect_document_language(text)
    
    return {
        'full_text': text,
        'character_count': len(text),
        'line_count': len(lines),
        'word_count': len(words),
        'language': language
    }

def save_ocr_results_to_db(document_id, ocr_text, language):
    """
    Save OCR results to database
    This would be called from your main app
    """
    # This is a placeholder - implement this in your main app
    # where you have access to your database session
    pass

def process_image_for_ocr(image_data):
    """
    Main function to process image and extract all text
    """
    # Detect language (we'll try multi-language first)
    initial_text = extract_text_from_image(image_data, language='eng+fas+ara')
    
    if not initial_text:
        return None
    
    # Get text statistics
    results = extract_all_text(initial_text)
    
    return results