#!/usr/bin/env python3
"""
Proper Bengali Physics Q&A Extractor
====================================

This script properly extracts Q&A pairs following the exact pattern:
- Question starts with "প্রশ্ন" and continues until "উত্তর"
- Answer starts with "উত্তর" and continues until next "প্রশ্ন"

Target Pages: 28-34, 36-64
"""

import json
import re
from pathlib import Path
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ProperQAExtractor:
    def __init__(self, json_path: str, output_dir: str):
        """Initialize the proper Q&A extractor"""
        self.json_path = Path(json_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Target pages: 28-34, 36-64
        self.target_pages = list(range(28, 35)) + list(range(36, 65))
        
        logger.info(f"Target pages: {self.target_pages}")
        logger.info(f"Total target pages: {len(self.target_pages)}")
        
        # Load JSON data
        with open(self.json_path, 'r', encoding='utf-8') as f:
            self.json_data = json.load(f)
    
    def extract_text_by_pages(self):
        """Extract all text organized by pages"""
        logger.info("Extracting text organized by pages...")
        
        pages_text = {}
        
        for page in self.json_data.get('pages', []):
            page_num = page.get('page', 0)
            if page_num in self.target_pages:
                page_text_lines = []
                
                for line in page.get('lines', []):
                    text = line.get('text', '').strip()
                    if text and len(text) > 1:
                        # Clean basic formatting
                        text = self.clean_text(text)
                        if text:
                            page_text_lines.append({
                                'text': text,
                                'confidence': line.get('confidence', 0)
                            })
                
                if page_text_lines:
                    pages_text[page_num] = page_text_lines
                    logger.info(f"✓ Page {page_num}: {len(page_text_lines)} text lines")
        
        logger.info(f"Extracted text from {len(pages_text)} pages")
        return pages_text
    
    def clean_text(self, text: str) -> str:
        """Clean text while preserving Bengali content"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove LaTeX and formatting artifacts
        text = re.sub(r'\\[a-zA-Z]+\{.*?\}', '', text)
        text = re.sub(r'\\[a-zA-Z]+', '', text)
        text = re.sub(r'\{[^}]*\}', '', text)
        text = re.sub(r'\\', '', text)
        
        # Clean table artifacts
        text = re.sub(r'\|+', '', text)
        text = re.sub(r'[-]{3,}', '', text)
        text = re.sub(r'[&$%#@]', '', text)
        
        # Clean Bengali punctuation
        text = re.sub(r'[।]+', '।', text)
        text = re.sub(r'\s*।\s*', '। ', text)
        
        return text.strip()
    
    def find_qa_patterns(self, pages_text):
        """Find Q&A patterns following প্রশ্ন → উত্তর → প্রশ্ন structure"""
        logger.info("Finding Q&A patterns...")
        
        qa_pairs = []
        
        for page_num in sorted(pages_text.keys()):
            logger.info(f"Processing page {page_num}...")
            text_lines = pages_text[page_num]
            
            # Combine all text from the page
            full_text = " ".join([line['text'] for line in text_lines])
            
            # Find all প্রশ্ন and উত্তর positions
            question_matches = list(re.finditer(r'প্রশ্ন', full_text, re.IGNORECASE))
            answer_matches = list(re.finditer(r'উত্তর', full_text, re.IGNORECASE))
            
            logger.info(f"Page {page_num}: Found {len(question_matches)} 'প্রশ্ন' and {len(answer_matches)} 'উত্তর'")
            
            # Process each question-answer pair
            for i, q_match in enumerate(question_matches):
                # Find the corresponding answer
                answer_match = None
                for a_match in answer_matches:
                    if a_match.start() > q_match.start():
                        answer_match = a_match
                        break
                
                if not answer_match:
                    continue
                
                # Find the end of this Q&A pair (next question or end of text)
                end_pos = len(full_text)
                if i + 1 < len(question_matches):
                    end_pos = question_matches[i + 1].start()
                
                # Extract question text (from প্রশ্ন to উত্তর)
                question_text = full_text[q_match.start():answer_match.start()].strip()
                question_text = re.sub(r'^প্রশ্ন\s*\d*[।:]?\s*', '', question_text, flags=re.IGNORECASE)
                
                # Extract answer text (from উত্তর to next প্রশ্ন or end)
                answer_text = full_text[answer_match.start():end_pos].strip()
                answer_text = re.sub(r'^উত্তর\s*[:：]?\s*', '', answer_text, flags=re.IGNORECASE)
                
                # Clean up the texts
                question_text = self.clean_qa_text(question_text)
                answer_text = self.clean_qa_text(answer_text)
                
                # Quality check
                if self.is_valid_qa(question_text, answer_text):
                    qa_pairs.append({
                        'question': question_text,
                        'answer': answer_text,
                        'page': page_num,
                        'confidence': self.calculate_confidence(text_lines)
                    })
                    logger.info(f"✓ Extracted Q&A from page {page_num}")
        
        logger.info(f"Total Q&A pairs extracted: {len(qa_pairs)}")
        return qa_pairs
    
    def clean_qa_text(self, text: str) -> str:
        """Clean Q&A text specifically"""
        if not text:
            return ""
        
        # Remove remaining formatting
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'^\W+', '', text)  # Remove leading non-word chars
        text = re.sub(r'\W+$', '।', text) if not text.endswith('।') else text  # Ensure proper ending
        
        return text.strip()
    
    def is_valid_qa(self, question: str, answer: str) -> bool:
        """Check if Q&A pair is valid"""
        if not question or not answer:
            return False
        
        # Quality criteria
        checks = [
            len(question) >= 5,           # Substantial question
            len(answer) >= 10,            # Substantial answer
            len(question) <= 500,         # Not too long (probably extraction error)
            len(answer) <= 1000,          # Not too long
            not question.lower().startswith('page'),  # Not page headers
            not question.startswith('অধ্যায়'),        # Not chapter headers
            'প্রশ্ন' not in question.lower(),          # Cleaned properly
            'উত্তর' not in answer.lower()             # Cleaned properly
        ]
        
        return sum(checks) >= 6  # At least 6 out of 8 criteria
    
    def calculate_confidence(self, text_lines):
        """Calculate average confidence for text lines"""
        if not text_lines:
            return 0.0
        
        confidences = [line.get('confidence', 0) for line in text_lines]
        return sum(confidences) / len(confidences)
    
    def save_qa_pairs(self, qa_pairs, filename="clean_bengali_qa.md"):
        """Save Q&A pairs in clean format"""
        output_path = self.output_dir / filename
        
        logger.info(f"Saving {len(qa_pairs)} Q&A pairs to {output_path}")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("\n# বাংলা পদার্থবিজ্ঞান - অধ্যায় ১ (প্রশ্ন-উত্তর)\n\n")
            
            # Group by page
            pages = {}
            for qa in qa_pairs:
                page = qa['page']
                if page not in pages:
                    pages[page] = []
                pages[page].append(qa)
            
            for page in sorted(pages.keys()):
                f.write(f"## পৃষ্ঠা {page}\n\n")
                
                for qa in pages[page]:
                    f.write(f"**প্রশ্ন:** {qa['question']}\n\n")
                    f.write(f"**উত্তর:** {qa['answer']}\n\n")
                    f.write("---\n\n")
        
        return output_path
    
    def process(self):
        """Main processing pipeline"""
        logger.info("Starting proper Q&A extraction...")
        
        # Step 1: Extract text by pages
        pages_text = self.extract_text_by_pages()
        
        # Step 2: Find Q&A patterns
        qa_pairs = self.find_qa_patterns(pages_text)
        
        # Step 3: Save results
        output_path = self.save_qa_pairs(qa_pairs)
        
        # Step 4: Generate summary
        self.generate_summary(qa_pairs, output_path)
        
        return qa_pairs, output_path
    
    def generate_summary(self, qa_pairs, output_path):
        """Generate processing summary"""
        logger.info("=== PROPER Q&A EXTRACTION SUMMARY ===")
        logger.info(f"Target pages: {len(self.target_pages)} pages (28-34, 36-64)")
        logger.info(f"Extracted Q&A pairs: {len(qa_pairs)}")
        
        # Page distribution
        page_counts = {}
        for qa in qa_pairs:
            page = qa['page']
            page_counts[page] = page_counts.get(page, 0) + 1
        
        logger.info(f"Q&A distribution by page:")
        for page in sorted(page_counts.keys()):
            logger.info(f"  Page {page}: {page_counts[page]} Q&A pairs")
        
        # Quality metrics
        avg_confidence = sum(qa['confidence'] for qa in qa_pairs) / len(qa_pairs) if qa_pairs else 0
        logger.info(f"Average confidence: {avg_confidence:.2f}")
        
        logger.info(f"Output file: {output_path}")
        logger.info("=== EXTRACTION COMPLETE ===")


def main():
    """Main function"""
    
    # Configuration
    JSON_PATH = "/home/risad/projects/1page/ch1.json"
    OUTPUT_DIR = "/home/risad/projects/1page/clean_qa_output"
    
    try:
        # Initialize extractor
        extractor = ProperQAExtractor(JSON_PATH, OUTPUT_DIR)
        
        # Run processing
        qa_pairs, output_path = extractor.process()
        
        print(f"\n✅ Proper Q&A extraction completed!")
        print(f"📊 Extracted {len(qa_pairs)} clean Q&A pairs")
        print(f"📝 Output file: {output_path}")
        print(f"\n🎯 Following প্রশ্ন → উত্তর → প্রশ্ন pattern!")
        print(f"🔥 Ready for your RAG system!")
        
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise

if __name__ == "__main__":
    main()
