"""
Extract PDF to JSON format with Mathpix API and download images
• Saves `.json` output alongside the source PDF
• Downloads any extracted images into a folder named `<pdf-stem>_assets/`
• Preserves all structural data, coordinates, confidence scores
• Requires: pip install mpxpy >= 0.4.0
"""
from pathlib import Path
import json
import re
import requests
from mpxpy.mathpix_client import MathpixClient

# ---------- 1. AUTHENTICATION ----------
# Your Mathpix API credentials
APP_ID = "ztriostechnologiesltd__5927b4_af5e59"  # Replace with your actual APP ID
APP_KEY = "d8274e627562f11a6ee3210c6db5d538495617e845eaacc99de03b44156df96b"  # Replace with your actual API KEY

client = MathpixClient(app_id=APP_ID, app_key=APP_KEY)

# ---------- 2. CONFIG ----------
# path to the PDF you want to convert
PDF_PATH = Path("/home/risad/projects/1page/10ms1page.pdf")

# where to put the resulting JSON
OUTPUT_DIR = PDF_PATH.parent
TIMEOUT_SEC = 30  # 5 minutes should be enough for 1 page

# Define assets directory
ASSETS_DIR = OUTPUT_DIR / f"{PDF_PATH.stem}_assets"

# ---------- 3. PROCESS PDF ----------
try:
    print(f"📄 Starting processing of {PDF_PATH.name}")
    print("⏳ Processing single page PDF...")
    
    pdf_job = client.pdf_new(
        file_path=str(PDF_PATH),  # local file
        convert_to_md=True,  # We want JSON, not markdown
    )
    
    print(f"🔄 PDF job created. Waiting for completion...")
    pdf_job.wait_until_complete(timeout=TIMEOUT_SEC)
    print("✅ PDF processing completed successfully")
    
except Exception as e:
    print(f"❌ Error processing PDF: {e}")
    exit(1)

# ---------- 4. SAVE MARKDOWN ----------
md_path = OUTPUT_DIR / f"{PDF_PATH.stem}.md"

# Get the Markdown data using available methods
try:
    # Try different approaches to get markdown content
    if hasattr(pdf_job, 'to_md_text'):
        md_data = pdf_job.to_md_text()
        print("✅ Using to_md_text method")
    elif hasattr(pdf_job, 'to_mmd_text'):
        md_data = pdf_job.to_mmd_text()
        print("✅ Using to_mmd_text method")
    else:
        raise AttributeError("No Markdown method found")
    
    # Save Markdown content
    if not isinstance(md_data, str):
        # If it's not a string, convert it
        md_data = str(md_data)
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md_data)
    
    print(f"✅ Markdown saved → {md_path}")
    
except Exception as e:
    print(f"❌ Error with Markdown methods: {e}")
    print("🔄 Trying to_md_file method...")
    try:
        # Try saving directly to file
        pdf_job.to_md_file(str(md_path))
        print(f"✅ Markdown saved directly → {md_path}")
        
        # Read it back to get the data for image extraction
        with open(md_path, 'r', encoding='utf-8') as f:
            md_data = f.read()
            
    except Exception as e2:
        print(f"❌ Trying to_mmd_file method...")
        try:
            pdf_job.to_mmd_file(str(md_path))
            print(f"✅ MMD Markdown saved directly → {md_path}")
            
            # Read it back to get the data for image extraction
            with open(md_path, 'r', encoding='utf-8') as f:
                md_data = f.read()
                
        except Exception as e3:
            print(f"❌ All Markdown methods failed: {e3}")
            exit(1)

# ---------- 5. EXTRACT AND DOWNLOAD IMAGES ----------
def extract_images_from_markdown(md_data, assets_dir):
    """Extract image URLs from Markdown data and download them"""
    # Create assets directory
    assets_dir.mkdir(exist_ok=True)
    
    downloaded_count = 0
    image_urls = set()  # Use set to avoid duplicates
    
    def find_images_in_markdown(text):
        """Find image URLs in Markdown text"""
        # Extract URLs from markdown image format: ![](URL) or ![alt](URL)
        if '![' in text and 'cdn.mathpix.com' in text:
            # Extract URL from markdown format
            urls = re.findall(r'!\[[^\]]*\]\((https://cdn\.mathpix\.com[^)]+)\)', text)
            for url in urls:
                image_urls.add(url)
        # Also check for plain URLs
        if 'cdn.mathpix.com' in text:
            # Find standalone URLs
            urls = re.findall(r'(https://cdn\.mathpix\.com\S+)', text)
            for url in urls:
                image_urls.add(url)
    
    # Search for images in the Markdown
    print("🔍 Scanning Markdown for Mathpix CDN URLs...")
    find_images_in_markdown(md_data)
    
    print(f"📋 Found {len(image_urls)} unique image URLs")
    
    # Download each unique image
    for i, url in enumerate(image_urls, 1):
        try:
            # Extract filename from URL - use the cropped filename part
            url_path = url.split('?')[0]  # Remove query parameters for filename
            filename = url_path.split('/')[-1]  # Get the last part (e.g., "2025_09_14_c7d22779c31830f56f53g-1.jpg")
            
            if not filename or '.' not in filename:
                filename = f"mathpix_image_{i}.jpg"
            
            print(f"📥 [{i}/{len(image_urls)}] Downloading: {filename}")
            print(f"🔗 URL: {url}")
            
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            
            # Save to assets directory
            asset_path = assets_dir / filename
            asset_path.write_bytes(response.content)
            downloaded_count += 1
            print(f"✅ Saved: {filename} ({len(response.content)} bytes)")
            
        except Exception as e:
            print(f"❌ Failed to download {url}: {e}")
    
    return downloaded_count

# Download images from the Markdown data
print(f"\n📥 Searching for images in Markdown data...")
dl_count = extract_images_from_markdown(md_data, ASSETS_DIR)

if dl_count > 0:
    print(f"✅ {dl_count} image(s) saved → {ASSETS_DIR}")
else:
    print("ℹ️  No images found in the Markdown data")

# ---------- 6. SUMMARY ----------
print(f"\n📊 Processing Summary:")
print(f"   📄 Source: {PDF_PATH.name}")
print(f"   📝 Markdown: {md_path.name}")
print(f"   🖼️  Images: {dl_count}")
print(f"   📁 Assets folder: {ASSETS_DIR.name}")

print("\n✅ Markdown extraction completed successfully!")