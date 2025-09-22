#!/usr/bin/env python3
"""
Bengali Physics JSON to Q&A Converter
=====================================

This script processes the Mathpix-extracted Bengali physics JSON data
and converts it into clean Q&A format for RAG integration.

Features:
- Extracts different question types (MCQ, direct Q&A, explanatory)
- Converts everything to unified Q&A format
- Cleans LaTeX formatting
- Handles image references
- Generates markdown output compatible with existing RAG system
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BengaliPhysicsProcessor:
    def __init__(self, json_path: str, assets_dir: str, output_dir: str):
        """
        Initialize the processor
        
        Args:
            json_path: Path to the Mathpix JSON file
            assets_dir: Directory containing extracted images
            output_dir: Directory to save processed output
        """
        self.json_path = Path(json_path)
        self.assets_dir = Path(assets_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Load JSON data
        logger.info(f"Loading JSON data from {self.json_path}")
        with open(self.json_path, 'r', encoding='utf-8') as f:
            self.json_data = json.load(f)
        
        # Storage for processed content
        self.qa_pairs = []
        self.mcqs = []
        self.explanatory_content = []
        self.all_text_lines = []
    
    def extract_all_text_lines(self) -> List[str]:
        """Extract all text lines from JSON data"""
        logger.info("Extracting all text lines from JSON...")
        
        text_lines = []
        for page in self.json_data.get('pages', []):
            for line in page.get('lines', []):
                text = line.get('text', '').strip()
                if text and len(text) > 2:  # Filter out very short fragments
                    # Clean basic formatting issues
                    text = self.clean_basic_formatting(text)
                    text_lines.append({
                        'text': text,
                        'confidence': line.get('confidence', 0),
                        'page': page.get('page', 0),
                        'line_id': line.get('id', ''),
                        'font_size': line.get('font_size', 0)
                    })
        
        logger.info(f"Extracted {len(text_lines)} text lines")
        return text_lines
    
    def clean_basic_formatting(self, text: str) -> str:
        """Clean basic formatting issues in text"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Clean LaTeX table formatting
        text = re.sub(r'\\begin\{tabular\}.*?\\end\{tabular\}', '', text, flags=re.DOTALL)
        text = re.sub(r'\\hline', '', text)
        text = re.sub(r'\\section\*\{(.*?)\}', r'\1', text)
        text = re.sub(r'\\\\\s*', '\n', text)
        text = re.sub(r'\\multicolumn\{.*?\}\{.*?\}', '', text)
        
        # Clean up Bengali text issues
        text = re.sub(r'[।]+', '।', text)  # Multiple periods to single
        text = re.sub(r'\s*।\s*', '। ', text)  # Proper spacing around periods
        
        return text.strip()
    
    def identify_question_types(self, text_lines: List[Dict]) -> Tuple[List[Dict], List[Dict], List[Dict]]:
        """Identify different types of questions and content"""
        logger.info("Identifying question types...")
        
        qa_pairs = []
        mcqs = []
        explanatory = []
        
        i = 0
        while i < len(text_lines):
            line = text_lines[i]
            text = line['text']
            
            # Pattern 1: Numbered questions (likely MCQs)
            if re.match(r'^\d+\.\s+.*[?।]', text):
                mcq_block = self.extract_mcq_block(text_lines, i)
                if mcq_block:
                    mcqs.append(mcq_block)
                    i = mcq_block.get('end_index', i + 1)
                else:
                    i += 1
            
            # Pattern 2: Direct Q&A format
            elif 'প্রশ্ন' in text and ('।' in text or '?' in text):
                qa_block = self.extract_qa_block(text_lines, i)
                if qa_block:
                    qa_pairs.append(qa_block)
                    i = qa_block.get('end_index', i + 1)
                else:
                    i += 1
            
            # Pattern 3: Answer indicators
            elif text.startswith('উত্তর') or text.startswith('উ:'):
                # This is likely an answer to a previous question
                if qa_pairs or mcqs:
                    # Try to associate with the last question
                    answer_text = text
                    if text.startswith('উত্তর'):
                        answer_text = re.sub(r'^উত্তর\s*[:：]\s*', '', answer_text)
                    elif text.startswith('উ:'):
                        answer_text = re.sub(r'^উ:\s*', '', answer_text)
                    
                    # Add to the last question if it doesn't have an answer
                    if mcqs and not mcqs[-1].get('answer'):
                        mcqs[-1]['answer'] = answer_text
                    elif qa_pairs and not qa_pairs[-1].get('answer'):
                        qa_pairs[-1]['answer'] = answer_text
                i += 1
            
            # Pattern 4: Explanatory content
            elif len(text) > 50 and not text.startswith(('ক)', 'খ)', 'গ)', 'ঘ)')):
                explanatory.append({
                    'content': text,
                    'confidence': line['confidence'],
                    'page': line['page'],
                    'index': i
                })
                i += 1
            
            else:
                i += 1
        
        logger.info(f"Found {len(qa_pairs)} Q&A pairs, {len(mcqs)} MCQs, {len(explanatory)} explanatory items")
        return qa_pairs, mcqs, explanatory
    
    def extract_mcq_block(self, text_lines: List[Dict], start_index: int) -> Optional[Dict]:
        """Extract a complete MCQ block starting from the given index"""
        if start_index >= len(text_lines):
            return None
        
        question_line = text_lines[start_index]
        question_text = question_line['text']
        
        # Look for options in the following lines
        options = []
        answer = None
        current_index = start_index + 1
        
        # Look ahead for options (ক), খ), গ), ঘ) or numbered options
        while current_index < len(text_lines) and current_index < start_index + 10:
            line_text = text_lines[current_index]['text']
            
            # Check for option patterns
            if re.match(r'^[কখগঘ]\)', line_text) or re.match(r'^\([কখগঘ]\)', line_text):
                options.append(line_text)
            elif line_text.startswith('উত্তর') or line_text.startswith('উ:'):
                answer = line_text
                break
            elif re.match(r'^\d+\.\s+', line_text):
                # Next question started
                break
            elif len(line_text) > 100:
                # Probably explanatory text, not part of this MCQ
                break
            
            current_index += 1
        
        if len(options) >= 2:  # At least 2 options to be considered MCQ
            return {
                'type': 'mcq',
                'question': question_text,
                'options': options,
                'answer': answer,
                'page': question_line['page'],
                'confidence': question_line['confidence'],
                'start_index': start_index,
                'end_index': current_index
            }
        
        return None
    
    def extract_qa_block(self, text_lines: List[Dict], start_index: int) -> Optional[Dict]:
        """Extract a Q&A block starting from the given index"""
        if start_index >= len(text_lines):
            return None
        
        question_line = text_lines[start_index]
        question_text = question_line['text']
        
        # Clean up question text
        question_text = re.sub(r'প্রশ্ন\s*\d*[।:]?\s*\([কখগঘ]\)\s*', '', question_text)
        question_text = re.sub(r'প্রশ্ন\s*\d*[।:]?\s*', '', question_text)
        
        # Look for answer in the following lines
        answer = None
        current_index = start_index + 1
        
        while current_index < len(text_lines) and current_index < start_index + 5:
            line_text = text_lines[current_index]['text']
            
            if line_text.startswith('উত্তর') or line_text.startswith('উ:'):
                answer = re.sub(r'^উত্তর\s*[:：]\s*', '', line_text)
                answer = re.sub(r'^উ:\s*', '', answer)
                break
            elif 'প্রশ্ন' in line_text:
                # Next question started
                break
            
            current_index += 1
        
        return {
            'type': 'qa',
            'question': question_text.strip(),
            'answer': answer.strip() if answer else None,
            'page': question_line['page'],
            'confidence': question_line['confidence'],
            'start_index': start_index,
            'end_index': current_index
        }
    
    def convert_to_unified_qa(self, qa_pairs: List[Dict], mcqs: List[Dict], explanatory: List[Dict]) -> List[Dict]:
        """Convert all content types to unified Q&A format"""
        logger.info("Converting all content to unified Q&A format...")
        
        unified_qa = []
        
        # Process direct Q&A pairs
        for qa in qa_pairs:
            if qa['question'] and qa.get('answer'):
                unified_qa.append({
                    'question': qa['question'],
                    'answer': qa['answer'],
                    'type': 'direct_qa',
                    'confidence': qa['confidence'],
                    'page': qa['page'],
                    'source': 'direct'
                })
        
        # Process MCQs
        for mcq in mcqs:
            if mcq['question']:
                # Format options nicely
                options_text = "বিকল্পসমূহ:\n"
                for i, option in enumerate(mcq['options'], 1):
                    clean_option = re.sub(r'^[কখগঘ]\)\s*', '', option)
                    clean_option = re.sub(r'^\([কখগঘ]\)\s*', '', clean_option)
                    options_text += f"({chr(2453 + i - 1)}) {clean_option}\n"  # ক, খ, গ, ঘ
                
                answer_text = options_text
                if mcq.get('answer'):
                    answer_text += f"\n{mcq['answer']}"
                
                unified_qa.append({
                    'question': mcq['question'],
                    'answer': answer_text.strip(),
                    'type': 'mcq',
                    'confidence': mcq['confidence'],
                    'page': mcq['page'],
                    'source': 'mcq'
                })
        
        # Process explanatory content into Q&A
        for exp in explanatory:
            content = exp['content']
            if len(content) > 100:  # Only process substantial content
                # Generate questions from explanatory content
                questions = self.generate_questions_from_content(content)
                for question in questions:
                    unified_qa.append({
                        'question': question,
                        'answer': content,
                        'type': 'explanatory',
                        'confidence': exp['confidence'],
                        'page': exp['page'],
                        'source': 'explanatory'
                    })
        
        logger.info(f"Generated {len(unified_qa)} unified Q&A pairs")
        return unified_qa
    
    def generate_questions_from_content(self, content: str) -> List[str]:
        """Generate questions from explanatory content"""
        questions = []
        
        # Simple heuristics to generate questions
        if 'পদার্থবিজ্ঞান' in content:
            questions.append("পদার্থবিজ্ঞান সম্পর্কে কী জানেন?")
        
        if 'রাশি' in content:
            questions.append("রাশি কাকে বলে?")
        
        if 'একক' in content:
            questions.append("একক সম্পর্কে ব্যাখ্যা করুন।")
        
        if 'পরিমাপ' in content:
            questions.append("পরিমাপ কী এবং কেন প্রয়োজন?")
        
        # If no specific questions generated, create a general one
        if not questions:
            # Extract first few words for a general question
            words = content.split()[:5]
            if len(words) >= 3:
                questions.append(f"{' '.join(words)} সম্পর্কে বিস্তারিত বলুন।")
        
        return questions
    
    def save_as_markdown(self, unified_qa: List[Dict], output_filename: str = "bengali_physics_qa.md"):
        """Save the unified Q&A as markdown file"""
        output_path = self.output_dir / output_filename
        
        logger.info(f"Saving {len(unified_qa)} Q&A pairs to {output_path}")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("# বাংলা পদার্থবিজ্ঞান - অধ্যায় ১: ভৌত রাশি এবং তাদের পরিমাপ\n\n")
            f.write("*Mathpix থেকে নিষ্কাশিত এবং Q&A ফরম্যাটে রূপান্তরিত*\n\n")
            f.write("---\n\n")
            
            for i, qa in enumerate(unified_qa, 1):
                f.write(f"## প্রশ্ন {i}\n\n")
                f.write(f"**প্রশ্ন:** {qa['question']}\n\n")
                f.write(f"**উত্তর:** {qa['answer']}\n\n")
                
                # Add metadata
                f.write(f"*ধরন: {qa['type']}, পৃষ্ঠা: {qa['page']}, আত্মবিশ্বাস: {qa['confidence']:.2f}*\n\n")
                f.write("---\n\n")
        
        logger.info(f"Successfully saved markdown file: {output_path}")
        return output_path
    
    def save_as_json(self, unified_qa: List[Dict], output_filename: str = "bengali_physics_qa.json"):
        """Save the unified Q&A as JSON file for further processing"""
        output_path = self.output_dir / output_filename
        
        logger.info(f"Saving structured data to {output_path}")
        
        output_data = {
            'metadata': {
                'source_file': str(self.json_path),
                'total_qa_pairs': len(unified_qa),
                'chapter': 'অধ্যায় ১: ভৌত রাশি এবং তাদের পরিমাপ',
                'language': 'bengali',
                'subject': 'physics'
            },
            'qa_pairs': unified_qa
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Successfully saved JSON file: {output_path}")
        return output_path
    
    def process_all(self):
        """Main processing pipeline"""
        logger.info("Starting Bengali physics processing pipeline...")
        
        # Step 1: Extract all text lines
        self.all_text_lines = self.extract_all_text_lines()
        
        # Step 2: Identify different question types
        qa_pairs, mcqs, explanatory = self.identify_question_types(self.all_text_lines)
        
        # Step 3: Convert to unified Q&A format
        unified_qa = self.convert_to_unified_qa(qa_pairs, mcqs, explanatory)
        
        # Step 4: Save outputs
        markdown_path = self.save_as_markdown(unified_qa)
        json_path = self.save_as_json(unified_qa)
        
        # Step 5: Generate summary
        self.generate_summary(unified_qa, markdown_path, json_path)
        
        return unified_qa, markdown_path, json_path
    
    def generate_summary(self, unified_qa: List[Dict], markdown_path: Path, json_path: Path):
        """Generate processing summary"""
        logger.info("=== PROCESSING SUMMARY ===")
        logger.info(f"Source JSON: {self.json_path}")
        logger.info(f"Total text lines processed: {len(self.all_text_lines)}")
        logger.info(f"Generated Q&A pairs: {len(unified_qa)}")
        
        # Count by type
        type_counts = {}
        for qa in unified_qa:
            type_counts[qa['type']] = type_counts.get(qa['type'], 0) + 1
        
        logger.info("Q&A by type:")
        for qa_type, count in type_counts.items():
            logger.info(f"  {qa_type}: {count}")
        
        logger.info(f"Markdown output: {markdown_path}")
        logger.info(f"JSON output: {json_path}")
        logger.info("=== PROCESSING COMPLETE ===")


def main():
    """Main function to run the processor"""
    
    # Configuration
    JSON_PATH = "/home/risad/projects/1page/ch1.json"
    ASSETS_DIR = "/home/risad/projects/1page/ch1_assets"
    OUTPUT_DIR = "/home/risad/projects/1page/processed_output"
    
    try:
        # Initialize processor
        processor = BengaliPhysicsProcessor(JSON_PATH, ASSETS_DIR, OUTPUT_DIR)
        
        # Run processing pipeline
        unified_qa, markdown_path, json_path = processor.process_all()
        
        print(f"\n✅ Processing completed successfully!")
        print(f"📝 Markdown file: {markdown_path}")
        print(f"📊 JSON file: {json_path}")
        print(f"🔢 Total Q&A pairs: {len(unified_qa)}")
        
    except Exception as e:
        logger.error(f"Processing failed: {e}")
        raise


if __name__ == "__main__":
    main()
