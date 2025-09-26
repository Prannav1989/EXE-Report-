import pdfplumber
import pandas as pd
import re
from datetime import datetime

import pandas as pd

def convert_csv_to_excel(csv_file, excel_file):
    df = pd.read_csv(csv_file)
    df.to_excel(excel_file, index=False)


def process_pdf(pdf_file, options):
    """Process PDF file and convert to CSV with custom formatting"""
    
    data_rows = []
    
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                page_data = extract_data_from_text(text, options)
                data_rows.extend(page_data)
    
    # Create DataFrame
    if data_rows:
        df = pd.DataFrame(data_rows)
        
        # Reorder columns if requested
        if options.get('timestamp_first', True):
            if 'Timestamp' in df.columns:
                cols = ['Timestamp'] + [col for col in df.columns if col != 'Timestamp']
                df = df[cols]
        
        # Remove Status column if requested
        if options.get('remove_status', True) and 'Status' in df.columns:
            df = df.drop('Status', axis=1)
        
        # Convert to CSV
        delimiter = options.get('delimiter', ',')
        csv_data = df.to_csv(index=False, sep=delimiter)
        
        # Add custom header
        institute_name = options.get('institute_name', 'Shriram Institute for Industrial Research')
        current_date = datetime.now().strftime('%d/%m/%Y, %H:%M')
        header = f"{institute_name}\nDownloaded On: {current_date}\n\n"
        
        return header + csv_data
    
    else:
        raise Exception("No data extracted from PDF")

def extract_data_from_text(text, options):
    """Extract structured data from PDF text"""
    
    lines = text.split('\n')
    data_rows = []
    
    # Find the data table
    start_index = find_data_start(lines)
    
    for i in range(start_index, len(lines)):
        line = lines[i].strip()
        if not line:
            continue
            
        # Parse data row (adjust regex based on your PDF structure)
        row_data = parse_data_row(line)
        if row_data and len(row_data) >= 7:  # Adjust based on expected columns
            data_rows.append(row_data)
    
    return data_rows

def find_data_start(lines):
    """Find the starting index of the data table"""
    for i, line in enumerate(lines):
        if re.search(r'ID\s+Device ID\s+Sensor Name', line, re.IGNORECASE):
            return i + 1  # Return next line after header
        elif re.search(r'^\d+\s+[a-f0-9]+\s+Sensor', line, re.IGNORECASE):
            return i  # Return current line if it looks like data
    return 0  # Default to start from beginning

def parse_data_row(line):
    """Parse a line of text into structured data"""
    
    # Enhanced regex pattern for your specific PDF format
    pattern = r'(\d+)\s+([a-f0-9]+)\s+(Sensor\s*-\s*\d+)\s+(active|inactive)\s+(\w+)\s+([\d/]+,\s*[\d:]+)\s+([\d.]+)\s+([\d.]+)'
    
    match = re.search(pattern, line, re.IGNORECASE)
    if match:
        return {
            'ID': match.group(1),
            'Device ID': match.group(2),
            'Sensor Name': match.group(3),
            'Status': match.group(4),
            'Location': match.group(5),
            'Timestamp': match.group(6),
            'Humidity': match.group(7),
            'Temperature': match.group(8)
        }
    
    # Fallback: try simple space splitting with validation
    parts = line.split()
    if len(parts) >= 8:
        try:
            return {
                'ID': parts[0],
                'Device ID': parts[1],
                'Sensor Name': ' '.join(parts[2:-6]),
                'Status': parts[-6],
                'Location': parts[-5],
                'Timestamp': f"{parts[-4]} {parts[-3]}",
                'Humidity': parts[-2],
                'Temperature': parts[-1]
            }
        except:
            pass
    
    return None