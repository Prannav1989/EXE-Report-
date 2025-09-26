import pdfplumber
import pandas as pd
import re
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import io
import base64
from flask import Flask, request, render_template_string, send_file, jsonify

class PDFProcessor:
    def __init__(self):
        self.column_options = {
            'ID': True,
            'Device ID': True,
            'Sensor Name': True,
            'Status': True,
            'Location': True,
            'Timestamp': True,
            'Humidity': True,
            'Temperature': True
        }
    
    def process_pdf_from_bytes(self, pdf_bytes, options):
        """Process PDF from bytes (for web uploads)"""
        
        # Update column options based on user selection
        if 'columns' in options:
            self.column_options.update(options['columns'])
        
        data_rows = []
        
        # Use BytesIO to handle the uploaded file bytes
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    page_data = self.extract_data_from_text(text, options)
                    data_rows.extend(page_data)
        
        if data_rows:
            df = pd.DataFrame(data_rows)
            
            # Filter columns based on user selection
            columns_to_keep = [col for col, keep in self.column_options.items() 
                             if keep and col in df.columns]
            df = df[columns_to_keep]
            
            # Apply additional formatting options
            if options.get('timestamp_first', True) and 'Timestamp' in df.columns:
                cols = ['Timestamp'] + [col for col in df.columns if col != 'Timestamp']
                df = df[cols]
            
            return df
        else:
            raise Exception("No data extracted from PDF")

    def extract_data_from_text(self, text, options):
        """Extract structured data from PDF text"""
        lines = text.split('\n')
        data_rows = []
        
        start_index = self.find_data_start(lines)
        
        for i in range(start_index, len(lines)):
            line = lines[i].strip()
            if not line:
                continue
                
            row_data = self.parse_data_row(line)
            if row_data:
                data_rows.append(row_data)
        
        return data_rows

    def find_data_start(self, lines):
        """Find the starting index of the data table"""
        for i, line in enumerate(lines):
            if re.search(r'ID\s+Device ID\s+Sensor Name', line, re.IGNORECASE):
                return i + 1
            elif re.search(r'^\d+\s+[a-f0-9]+\s+Sensor', line, re.IGNORECASE):
                return i
        return 0

    def parse_data_row(self, line):
        """Parse a line of text into structured data"""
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
        
        # Fallback parsing
        parts = line.split()
        if len(parts) >= 8:
            try:
                sensor_name_parts = []
                j = 2
                while j < len(parts) - 6:
                    sensor_name_parts.append(parts[j])
                    j += 1
                
                return {
                    'ID': parts[0],
                    'Device ID': parts[1],
                    'Sensor Name': ' '.join(sensor_name_parts),
                    'Status': parts[j],
                    'Location': parts[j+1],
                    'Timestamp': f"{parts[j+2]} {parts[j+3]}",
                    'Humidity': parts[j+4],
                    'Temperature': parts[j+5]
                }
            except Exception as e:
                print(f"Error parsing line: {line}, Error: {e}")
                return None
        
        return None

    def convert_to_csv(self, df, options):
        """Convert DataFrame to CSV with custom header"""
        delimiter = options.get('delimiter', ',')
        csv_data = df.to_csv(index=False, sep=delimiter)
        
        # Add custom header
        institute_name = options.get('institute_name', 'KLED Measurements Sensing Pvt Ltd')
        current_date = datetime.now().strftime('%d/%m/%Y, %H:%M')
        start_date = options.get('start_date', '01/09/2025, 05:30')
        end_date = options.get('end_date', '04/09/2025, 05:30')
        
        header = f"{institute_name}\nDownloaded On: {current_date}\nStart Date: {start_date}\nEnd Date: {end_date}\n\n"
        
        return header + csv_data

    def convert_to_pdf_bytes(self, df, options):
        """Convert DataFrame to PDF bytes (for web download)"""
        
        # Create a bytes buffer for the PDF
        buffer = io.BytesIO()
        
        try:
            doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=0.5*inch)
            elements = []
            styles = getSampleStyleSheet()
            
            # Custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Normal'],
                fontSize=16,
                textColor=colors.HexColor('#2E86AB'),
                alignment=1,
                spaceAfter=12,
            )
            
            info_style = ParagraphStyle(
                'CustomInfo',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.HexColor('#555555'),
                alignment=1,
                spaceAfter=3,
            )
            
            # Add title and info
            institute_name = options.get('institute_name', 'KLED Measurements Sensing Pvt Ltd')
            title = Paragraph(institute_name, title_style)
            elements.append(title)
            elements.append(Spacer(1, 0.2*inch))
            
            current_date = datetime.now().strftime('%d/%m/%Y, %H:%M')
            start_date = options.get('start_date', '01/09/2025, 05:30')
            end_date = options.get('end_date', '04/09/2025, 05:30')
            
            elements.append(Paragraph(f"Downloaded On: {current_date}", info_style))
            elements.append(Paragraph(f"Start Date: {start_date}", info_style))
            elements.append(Paragraph(f"End Date: {end_date}", info_style))
            elements.append(Spacer(1, 0.3*inch))
            
            # Prepare table data
            table_data = [df.columns.tolist()]
            table_data.extend(df.values.tolist())
            
            # Create table
            table = Table(table_data)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2E86AB')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#F8F9FA')),
                ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#DDDDDD')),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), 
                 [colors.HexColor('#FFFFFF'), colors.HexColor('#F0F8FF')]),
            ]))
            
            elements.append(table)
            doc.build(elements)
            
            # Get the PDF bytes
            pdf_bytes = buffer.getvalue()
            buffer.close()
            
            return pdf_bytes
            
        except Exception as e:
            buffer.close()
            raise Exception(f"Error creating PDF: {e}")

    def process_uploaded_file(self, uploaded_file, output_format, options):
        """Main processing function for uploaded files"""
        
        # Read the uploaded file bytes
        pdf_bytes = uploaded_file.read()
        
        # Process PDF and get DataFrame
        df = self.process_pdf_from_bytes(pdf_bytes, options)
        
        if output_format.lower() == 'csv':
            csv_content = self.convert_to_csv(df, options)
            return csv_content.encode('utf-8'), 'text/csv'
            
        elif output_format.lower() == 'pdf':
            pdf_bytes = self.convert_to_pdf_bytes(df, options)
            return pdf_bytes, 'application/pdf'
        
        elif output_format.lower() == 'excel':
            # For Excel, we'll use a buffer
            buffer = io.BytesIO()
            df.to_excel(buffer, index=False, engine='openpyxl')
            excel_bytes = buffer.getvalue()
            buffer.close()
            return excel_bytes, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        
        else:
            raise ValueError("Unsupported output format")

# Flask Web Application
app = Flask(__name__)

# HTML template for the web interface
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PDF Data Extractor</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background-color: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2E86AB;
            text-align: center;
        }
        .form-group {
            margin-bottom: 20px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
        }
        input, select {
            width: 100%;
            padding: 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .checkbox-group {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }
        .checkbox-item {
            display: flex;
            align-items: center;
        }
        .checkbox-item input {
            width: auto;
            margin-right: 10px;
        }
        button {
            background-color: #2E86AB;
            color: white;
            padding: 12px 24px;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 16px;
            width: 100%;
        }
        button:hover {
            background-color: #1a5a7a;
        }
        .message {
            padding: 10px;
            margin: 10px 0;
            border-radius: 4px;
            text-align: center;
        }
        .success {
            background-color: #d4edda;
            color: #155724;
        }
        .error {
            background-color: #f8d7da;
            color: #721c24;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>PDF Data Extractor</h1>
        
        {% if message %}
        <div class="message {{ message_type }}">{{ message }}</div>
        {% endif %}
        
        <form action="/convert" method="post" enctype="multipart/form-data">
            <div class="form-group">
                <label for="file">PDF File:</label>
                <input type="file" id="file" name="file" accept=".pdf" required>
            </div>
            
            <div class="form-group">
                <label for="format">Output Format:</label>
                <select id="format" name="format" required>
                    <option value="pdf">PDF</option>
                    <option value="csv">CSV</option>
                    <option value="excel">Excel</option>
                </select>
            </div>
            
            <div class="form-group">
                <label>Columns to Include:</label>
                <div class="checkbox-group">
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_id" name="columns" value="ID" checked>
                        <label for="col_id">ID</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_device_id" name="columns" value="Device ID" checked>
                        <label for="col_device_id">Device ID</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_sensor_name" name="columns" value="Sensor Name" checked>
                        <label for="col_sensor_name">Sensor Name</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_status" name="columns" value="Status" checked>
                        <label for="col_status">Status</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_location" name="columns" value="Location" checked>
                        <label for="col_location">Location</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_timestamp" name="columns" value="Timestamp" checked>
                        <label for="col_timestamp">Timestamp</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_humidity" name="columns" value="Humidity" checked>
                        <label for="col_humidity">Humidity</label>
                    </div>
                    <div class="checkbox-item">
                        <input type="checkbox" id="col_temperature" name="columns" value="Temperature" checked>
                        <label for="col_temperature">Temperature</label>
                    </div>
                </div>
            </div>
            
            <div class="form-group">
                <label for="institute_name">Institute Name:</label>
                <input type="text" id="institute_name" name="institute_name" value="KLED Measurements Sensing Pvt Ltd">
            </div>
            
            <div class="form-group">
                <label for="start_date">Start Date:</label>
                <input type="text" id="start_date" name="start_date" value="01/09/2025, 05:30">
            </div>
            
            <div class="form-group">
                <label for="end_date">End Date:</label>
                <input type="text" id="end_date" name="end_date" value="04/09/2025, 05:30">
            </div>
            
            <button type="submit">Convert File</button>
        </form>
    </div>
</body>
</html>
"""

@app.route('/')
def index():
    """Main page with the upload form"""
    return render_template_string(HTML_TEMPLATE)

@app.route('/convert', methods=['POST'])
def convert_pdf():
    """Handle file conversion"""
    try:
        if 'file' not in request.files:
            return render_template_string(HTML_TEMPLATE, 
                                        message="No file uploaded", 
                                        message_type="error")
        
        uploaded_file = request.files['file']
        if uploaded_file.filename == '':
            return render_template_string(HTML_TEMPLATE, 
                                        message="No file selected", 
                                        message_type="error")
        
        if not uploaded_file.filename.lower().endswith('.pdf'):
            return render_template_string(HTML_TEMPLATE, 
                                        message="Please upload a PDF file", 
                                        message_type="error")
        
        output_format = request.form.get('format', 'pdf')
        
        # Get options from form
        options = {
            'institute_name': request.form.get('institute_name', 'KLED Measurements Sensing Pvt Ltd'),
            'start_date': request.form.get('start_date', '01/09/2025, 05:30'),
            'end_date': request.form.get('end_date', '04/09/2025, 05:30'),
            'timestamp_first': True,
            'delimiter': ',',
            'columns': {}
        }
        
        # Get column selections
        selected_columns = request.form.getlist('columns')
        for col in ['ID', 'Device ID', 'Sensor Name', 'Status', 'Location', 'Timestamp', 'Humidity', 'Temperature']:
            options['columns'][col] = col in selected_columns
        
        processor = PDFProcessor()
        
        file_bytes, mime_type = processor.process_uploaded_file(
            uploaded_file, output_format, options
        )
        
        filename = f"converted_file.{output_format}"
        
        return send_file(
            io.BytesIO(file_bytes),
            mimetype=mime_type,
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        return render_template_string(HTML_TEMPLATE, 
                                    message=f"Error processing file: {str(e)}", 
                                    message_type="error")

def get_user_options():
    """Get user preferences for processing"""
    options = {
        'institute_name': 'KLED Measurements Sensing Pvt Ltd',
        'start_date': '01/09/2025, 05:30',
        'end_date': '04/09/2025, 05:30',
        'timestamp_first': True,
        'delimiter': ',',
    }
    
    columns = {
        'ID': True,
        'Device ID': True,
        'Sensor Name': True,
        'Status': False,
        'Location': True,
        'Timestamp': True,
        'Humidity': True,
        'Temperature': True,
    }
    
    options['columns'] = columns
    return options

if __name__ == "__main__":
    # Run on port 5001 since 5000 is occupied
    print("Starting PDF Data Extractor web application...")
    print("Access the application at: http://localhost:5001")
    print("Press Ctrl+C to stop the server")
    
    app.run(host='0.0.0.0', port=5001, debug=True)