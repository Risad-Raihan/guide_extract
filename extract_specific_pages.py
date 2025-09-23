#!/usr/bin/env python3
"""
Selective Page Extraction for Bengali Physics Q&A
=================================================

This script extracts only the specified pages (10-16, 18-46) from the Bengali physics JSON
and creates clean Q&A pairs suitable for adding to your existing RAG system.

Target Pages: 28-34, 36-64 (good Q&A format, broad questions)
Output: Clean markdown Q&A pairs only
"""

import json
import re
from pathlib import Path
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SelectivePageExtractor:
    def __init__(self, json_path: str, output_dir: str):
        """Initialize the selective extractor"""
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
    
    def extract_target_pages(self):
        """Extract only the target pages from JSON data"""
        logger.info("Extracting target pages...")
        
        target_page_data = []
        
        for page in self.json_data.get('pages', []):
            page_num = page.get('page', 0)
            if page_num in self.target_pages:
                target_page_data.append(page)
                logger.info(f"✓ Found target page {page_num}")
        
        logger.info(f"Extracted {len(target_page_data)} target pages")
        return target_page_data
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize Bengali text"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Clean LaTeX formatting
        text = re.sub(r'\\begin\{.*?\}.*?\\end\{.*?\}', '', text, flags=re.DOTALL)
        text = re.sub(r'\\[a-zA-Z]+\{.*?\}', '', text)
        text = re.sub(r'\\[a-zA-Z]+', '', text)
        text = re.sub(r'\\\\\s*', '\n', text)
        text = re.sub(r'\\hline', '', text)
        text = re.sub(r'\|', '', text)
        
        # Clean Bengali punctuation
        text = re.sub(r'[।]+', '।', text)  # Multiple periods to single
        text = re.sub(r'\s*।\s*', '। ', text)  # Proper spacing
        
        # Remove extra symbols
        text = re.sub(r'[&\$%#@]', '', text)
        text = re.sub(r'[-]{3,}', '', text)
        
        return text.strip()
    
    def extract_qa_from_pages(self, target_pages):
        """Extract Q&A pairs from target pages"""
        logger.info("Extracting Q&A pairs from target pages...")
        
        qa_pairs = []
        
        for page in target_pages:
            page_num = page.get('page', 0)
            logger.info(f"Processing page {page_num}...")
            
            lines = page.get('lines', [])
            
            # Group lines into potential Q&A blocks
            i = 0
            while i < len(lines):
                line = lines[i]
                text = self.clean_text(line.get('text', ''))
                
                if not text or len(text) < 5:
                    i += 1
                    continue
                
                # Look for question patterns
                is_question = self.is_question(text)
                
                if is_question:
                    qa_block = self.extract_qa_block(lines, i, page_num)
                    if qa_block and self.is_good_qa(qa_block):
                        qa_pairs.append(qa_block)
                        i = qa_block.get('end_index', i + 1)
                    else:
                        i += 1
                else:
                    i += 1
        
        logger.info(f"Extracted {len(qa_pairs)} Q&A pairs from target pages")
        return qa_pairs
    
    def is_question(self, text: str) -> bool:
        """Determine if text is likely a question"""
        # Bengali question indicators
        question_indicators = [
            'কী', 'কি', 'কেন', 'কীভাবে', 'কোন', 'কত', 'কার', 'কাকে', 'কাক',
            'প্রশ্ন', '?', '।'
        ]
        
        # Check for question patterns
        has_indicator = any(indicator in text for indicator in question_indicators)
        
        # Check for typical Q&A format patterns
        qa_patterns = [
            r'প্রশ্ন\s*\d*[।:]?\s*\([কখগঘ]\)',  # প্রশ্ন (ক)
            r'প্রশ্ন\s*\d*[।:]?',              # প্রশ্ন
            r'\d+\.\s*\([কখগঘ]\)',              # 1. (ক)
            r'^\([কখগঘ]\)',                     # (ক)
        ]
        
        has_pattern = any(re.search(pattern, text) for pattern in qa_patterns)
        
        # Length and structure checks
        reasonable_length = 10 <= len(text) <= 300
        
        return (has_indicator or has_pattern) and reasonable_length
    
    def extract_qa_block(self, lines, start_index, page_num):
        """Extract a complete Q&A block"""
        if start_index >= len(lines):
            return None
        
        question_line = lines[start_index]
        question_text = self.clean_text(question_line.get('text', ''))
        
        # Clean up question text
        question_text = re.sub(r'প্রশ্ন\s*\d*[।:]?\s*\([কখগঘ]\)\s*', '', question_text)
        question_text = re.sub(r'প্রশ্ন\s*\d*[।:]?\s*', '', question_text)
        question_text = re.sub(r'^\d+\.\s*\([কখগঘ]\)\s*', '', question_text)
        question_text = re.sub(r'^\([কখগঘ]\)\s*', '', question_text)
        
        # Look for answer in following lines
        answer_parts = []
        current_index = start_index + 1
        confidence_scores = [question_line.get('confidence', 0)]
        
        # Look ahead for answer (max 5 lines)
        while current_index < len(lines) and current_index < start_index + 5:
            line = lines[current_index]
            line_text = self.clean_text(line.get('text', ''))
            
            if not line_text:
                current_index += 1
                continue
            
            # Check if this looks like an answer
            if (line_text.startswith('উত্তর') or 
                line_text.startswith('উ:') or
                (not self.is_question(line_text) and len(line_text) > 10)):
                
                # Clean answer text
                if line_text.startswith('উত্তর'):
                    line_text = re.sub(r'^উত্তর\s*[:：]\s*', '', line_text)
                elif line_text.startswith('উ:'):
                    line_text = re.sub(r'^উ:\s*', '', line_text)
                
                answer_parts.append(line_text)
                confidence_scores.append(line.get('confidence', 0))
                current_index += 1
            elif self.is_question(line_text):
                # Next question started, stop here
                break
            else:
                # Might be continuation of answer
                if len(answer_parts) > 0 and len(line_text) > 10:
                    answer_parts.append(line_text)
                    confidence_scores.append(line.get('confidence', 0))
                current_index += 1
        
        # Combine answer parts
        answer = ' '.join(answer_parts).strip()
        avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0
        
        if answer and len(answer) > 5:
            return {
                'question': question_text.strip(),
                'answer': answer,
                'page': page_num,
                'confidence': avg_confidence,
                'start_index': start_index,
                'end_index': current_index
            }
        
        return None
    
    def is_good_qa(self, qa_block):
        """Check if Q&A block meets quality criteria"""
        if not qa_block:
            return False
        
        question = qa_block['question']
        answer = qa_block['answer']
        confidence = qa_block['confidence']
        
        # Quality checks
        checks = [
            len(question) >= 10,  # Substantial question
            len(answer) >= 10,    # Substantial answer
            confidence > 0.3,     # Reasonable OCR confidence
            not question.startswith('হলো।'),  # Not incomplete
            not question.startswith('করা'),   # Not incomplete
            '?' in question or question.endswith('।'),  # Proper question format
        ]
        
        return sum(checks) >= 4  # At least 4 out of 6 criteria
    
    def save_clean_qa(self, qa_pairs, filename="selected_bengali_qa.md"):
        """Save clean Q&A pairs as markdown"""
        output_path = self.output_dir / filename
        
        logger.info(f"Saving {len(qa_pairs)} Q&A pairs to {output_path}")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("# নির্বাচিত বাংলা পদার্থবিজ্ঞান প্রশ্নোত্তর\n\n")
            f.write("*পৃষ্ঠা ২৮-৩৪, ৩৬-৬৪ থেকে নির্বাচিত উচ্চমানের প্রশ্নোত্তর*\n\n")
            f.write("---\n\n")
            
            for i, qa in enumerate(qa_pairs, 1):
                f.write(f"## প্রশ্ন {i}\n\n")
                f.write(f"**প্রশ্ন:** {qa['question']}\n\n")
                f.write(f"**উত্তর:** {qa['answer']}\n\n")
                f.write(f"*পৃষ্ঠা: {qa['page']}, আত্মবিশ্বাস: {qa['confidence']:.2f}*\n\n")
                f.write("---\n\n")
        
        return output_path
    
    def create_appendable_format(self, qa_pairs, filename="bengali_qa_for_append.md"):
        """Create a clean format that can be easily appended to existing combined_physics.md"""
        output_path = self.output_dir / filename
        
        logger.info(f"Creating appendable format with {len(qa_pairs)} Q&A pairs")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("\n\n# বাংলা পদার্থবিজ্ঞান - অধ্যায় ১ (নির্বাচিত অংশ)\n\n")
            
            # Group by page for better organization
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
        logger.info("Starting selective page extraction...")
        
        # Step 1: Extract target pages
        target_pages = self.extract_target_pages()
        
        # Step 2: Extract Q&A from target pages
        qa_pairs = self.extract_qa_from_pages(target_pages)
        
        # Step 3: Save in different formats
        clean_path = self.save_clean_qa(qa_pairs)
        appendable_path = self.create_appendable_format(qa_pairs)
        
        # Step 4: Generate summary
        self.generate_summary(qa_pairs, clean_path, appendable_path)
        
        return qa_pairs, clean_path, appendable_path
    
    def generate_summary(self, qa_pairs, clean_path, appendable_path):
        """Generate processing summary"""
        logger.info("=== SELECTIVE EXTRACTION SUMMARY ===")
        logger.info(f"Target pages: {len(self.target_pages)} pages (28-34, 36-64)")
        logger.info(f"Extracted Q&A pairs: {len(qa_pairs)}")
        
        # Quality metrics
        high_conf = sum(1 for qa in qa_pairs if qa['confidence'] > 0.7)
        med_conf = sum(1 for qa in qa_pairs if 0.4 < qa['confidence'] <= 0.7)
        low_conf = sum(1 for qa in qa_pairs if qa['confidence'] <= 0.4)
        
        logger.info(f"Quality distribution:")
        logger.info(f"  High confidence (>0.7): {high_conf}")
        logger.info(f"  Medium confidence (0.4-0.7): {med_conf}")
        logger.info(f"  Low confidence (≤0.4): {low_conf}")
        
        # Page distribution
        page_counts = {}
        for qa in qa_pairs:
            page = qa['page']
            page_counts[page] = page_counts.get(page, 0) + 1
        
        logger.info(f"Page distribution:")
        for page in sorted(page_counts.keys()):
            logger.info(f"  Page {page}: {page_counts[page]} Q&A pairs")
        
        logger.info(f"Output files:")
        logger.info(f"  Clean format: {clean_path}")
        logger.info(f"  Appendable format: {appendable_path}")
        logger.info("=== EXTRACTION COMPLETE ===")


def main():
    """Main function"""
    
    # Configuration
    JSON_PATH = "/home/risad/projects/1page/ch1.json"
    OUTPUT_DIR = "/home/risad/projects/1page/selected_output"
    
    try:
        # Initialize extractor
        extractor = SelectivePageExtractor(JSON_PATH, OUTPUT_DIR)
        
        # Run processing
        qa_pairs, clean_path, appendable_path = extractor.process()
        
        print(f"\n✅ Selective extraction completed!")
        print(f"📊 Extracted {len(qa_pairs)} Q&A pairs from pages 28-34, 36-64")
        print(f"📝 Clean format: {clean_path}")
        print(f"📝 Appendable format: {appendable_path}")
        print(f"\n🎯 Ready to append to your existing combined_physics.md!")
        
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise

if __name__ == "__main__":
    main()
