#!/usr/bin/env python3
"""
RAG Integration Script
=====================

This script integrates the processed Bengali physics Q&A with your existing RAG system.
It merges the new Bengali content with your existing combined_physics.md file.
"""
import re
import json
from pathlib import Path
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def integrate_bengali_content():
    """Integrate Bengali Q&A content with existing RAG system"""
    
    # Paths
    BENGALI_QA_PATH = "/home/risad/projects/1page/processed_output/bengali_physics_qa.md"
    EXISTING_COMBINED_PATH = "/home/risad/projects/1page/combined_physics.md"
    OUTPUT_PATH = "/home/risad/projects/1page/combined_physics_with_bengali.md"
    
    logger.info("Starting RAG integration...")
    
    # Read existing combined physics content
    logger.info(f"Reading existing content from {EXISTING_COMBINED_PATH}")
    with open(EXISTING_COMBINED_PATH, 'r', encoding='utf-8') as f:
        existing_content = f.read()
    
    # Read Bengali Q&A content
    logger.info(f"Reading Bengali Q&A content from {BENGALI_QA_PATH}")
    with open(BENGALI_QA_PATH, 'r', encoding='utf-8') as f:
        bengali_content = f.read()
    
    # Create integrated content
    logger.info("Merging content...")
    integrated_content = existing_content + "\n\n" + "="*80 + "\n\n" + bengali_content
    
    # Save integrated content
    logger.info(f"Saving integrated content to {OUTPUT_PATH}")
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        f.write(integrated_content)
    
    # Get statistics
    existing_lines = len(existing_content.split('\n'))
    bengali_lines = len(bengali_content.split('\n'))
    total_lines = len(integrated_content.split('\n'))
    
    logger.info("=== INTEGRATION SUMMARY ===")
    logger.info(f"Original content: {existing_lines:,} lines")
    logger.info(f"Bengali content: {bengali_lines:,} lines") 
    logger.info(f"Combined content: {total_lines:,} lines")
    logger.info(f"Output file: {OUTPUT_PATH}")
    logger.info("=== INTEGRATION COMPLETE ===")
    
    return OUTPUT_PATH

def create_quality_filtered_version():
    """Create a quality-filtered version with only high-confidence Q&A pairs"""
    
    BENGALI_JSON_PATH = "/home/risad/projects/1page/processed_output/bengali_physics_qa.json"
    OUTPUT_PATH = "/home/risad/projects/1page/high_quality_bengali_qa.md"
    
    logger.info("Creating quality-filtered version...")
    
    # Load JSON data
    with open(BENGALI_JSON_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    qa_pairs = data['qa_pairs']
    
    # Filter by confidence and quality
    high_quality_pairs = []
    for qa in qa_pairs:
        # Quality criteria
        if (qa['confidence'] > 0.5 and  # Good OCR confidence
            len(qa['question']) > 10 and  # Substantial question
            len(qa['answer']) > 5 and     # Substantial answer
            not qa['question'].startswith('হলো।') and  # Filter incomplete questions
            '?' in qa['question'] or qa['question'].endswith('।')):  # Proper question format
            
            high_quality_pairs.append(qa)
    
    logger.info(f"Filtered to {len(high_quality_pairs)} high-quality pairs from {len(qa_pairs)} total")
    
    # Create markdown
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        f.write("# উচ্চমানের বাংলা পদার্থবিজ্ঞান প্রশ্নোত্তর\n\n")
        f.write("*উচ্চ আত্মবিশ্বাস স্কোর সহ নির্বাচিত প্রশ্নোত্তর*\n\n")
        f.write("---\n\n")
        
        for i, qa in enumerate(high_quality_pairs, 1):
            f.write(f"## প্রশ্ন {i}\n\n")
            f.write(f"**প্রশ্ন:** {qa['question']}\n\n")
            f.write(f"**উত্তর:** {qa['answer']}\n\n")
            f.write(f"*আত্মবিশ্বাস: {qa['confidence']:.2f}, ধরন: {qa['type']}*\n\n")
            f.write("---\n\n")
    
    logger.info(f"High-quality version saved to: {OUTPUT_PATH}")
    return OUTPUT_PATH, len(high_quality_pairs)

def improve_mcq_detection():
    """Improve MCQ detection by looking for standalone numbered questions"""
    
    JSON_PATH = "/home/risad/projects/1page/ch1.json"
    OUTPUT_PATH = "/home/risad/projects/1page/detected_mcqs.md"
    
    logger.info("Improving MCQ detection...")
    
    # Load JSON data
    with open(JSON_PATH, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    mcqs = []
    
    # Look for numbered questions
    for page in data.get('pages', []):
        for line in page.get('lines', []):
            text = line.get('text', '').strip()
            
            # Pattern: starts with number and dot, contains question
            if re.match(r'^\d+\.\s+.*[।?]', text) and len(text) > 20:
                mcqs.append({
                    'question': text,
                    'page': page.get('page', 0),
                    'confidence': line.get('confidence', 0)
                })
    
    logger.info(f"Detected {len(mcqs)} potential MCQs")
    
    # Save detected MCQs
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        f.write("# সনাক্তকৃত বহুনির্বাচনি প্রশ্ন (MCQ)\n\n")
        
        for i, mcq in enumerate(mcqs, 1):
            f.write(f"## MCQ {i}\n\n")
            f.write(f"**প্রশ্ন:** {mcq['question']}\n\n")
            f.write(f"*পৃষ্ঠা: {mcq['page']}, আত্মবিশ্বাস: {mcq['confidence']:.2f}*\n\n")
            f.write("---\n\n")
    
    logger.info(f"MCQs saved to: {OUTPUT_PATH}")
    return OUTPUT_PATH, len(mcqs)

def main():
    """Main integration function"""
    
    try:
        # Step 1: Create quality-filtered version
        logger.info("Step 1: Creating quality-filtered version...")
        quality_path, quality_count = create_quality_filtered_version()
        
        # Step 2: Improve MCQ detection
        logger.info("Step 2: Improving MCQ detection...")
        import re  # Import here since it's used in improve_mcq_detection
        mcq_path, mcq_count = improve_mcq_detection()
        
        # Step 3: Integrate with existing RAG content
        logger.info("Step 3: Integrating with existing RAG content...")
        integrated_path = integrate_bengali_content()
        
        print("\n" + "="*60)
        print("🎉 RAG INTEGRATION COMPLETED SUCCESSFULLY!")
        print("="*60)
        print(f"📊 Quality-filtered Q&A: {quality_count} pairs")
        print(f"📝 File: {quality_path}")
        print()
        print(f"❓ Detected MCQs: {mcq_count} questions")
        print(f"📝 File: {mcq_path}")
        print()
        print(f"🔗 Integrated RAG content:")
        print(f"📝 File: {integrated_path}")
        print()
        print("📋 NEXT STEPS:")
        print("1. Review the quality-filtered content")
        print("2. Check detected MCQs for accuracy")
        print("3. Use integrated file for your RAG system")
        print("4. Test RAG performance with Bengali queries")
        
    except Exception as e:
        logger.error(f"Integration failed: {e}")
        raise

if __name__ == "__main__":
    main()
