// Authentication logic
let authToken = null;

document.getElementById('loginForm').addEventListener('submit', async function(e) {
    e.preventDefault();
    
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;
    const messageDiv = document.getElementById('loginMessage');
    
    try {
        const response = await fetch('/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ username, password })
        });
        
        const data = await response.json();
        
        if (data.success) {
            authToken = 'valid_token_' + Math.random().toString(36).substr(2, 9);
            showMainScreen();
        } else {
            messageDiv.textContent = data.message;
            messageDiv.className = 'message error';
        }
    } catch (error) {
        messageDiv.textContent = 'Login failed: ' + error.message;
        messageDiv.className = 'message error';
    }
});

function showMainScreen() {
    document.getElementById('loginScreen').classList.remove('active');
    document.getElementById('mainScreen').classList.add('active');
}

document.getElementById('logoutBtn').addEventListener('click', function() {
    authToken = null;
    document.getElementById('mainScreen').classList.remove('active');
    document.getElementById('loginScreen').classList.add('active');
    // Clear form fields
    document.getElementById('loginForm').reset();
});

// PDF Conversion Logic
let pdfFile = null;
let csvData = null;

// DOM elements
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const fileInfo = document.getElementById('fileInfo');
const convertBtn = document.getElementById('convertBtn');
const downloadBtn = document.getElementById('downloadBtn');
const downloadExcelBtn = document.getElementById('downloadExcelBtn');
const statusMessage = document.getElementById('statusMessage');
const previewTableContainer = document.getElementById('previewTableContainer');
const progressBar = document.getElementById('progressBar');
const progress = document.getElementById('progress');

// Event listeners for PDF conversion
uploadArea.addEventListener('click', () => fileInput.click());
uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('highlight');
});
uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('highlight');
});
uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('highlight');
    
    if (e.dataTransfer.files.length) {
        handleFileSelect(e.dataTransfer.files[0]);
    }
});

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length) {
        handleFileSelect(e.target.files[0]);
    }
});

convertBtn.addEventListener('click', convertPdfToCsv);
downloadBtn.addEventListener('click', downloadCsv);
downloadExcelBtn.addEventListener('click', downloadExcel);

// File handling functions
function handleFileSelect(file) {
    if (file.type !== 'application/pdf') {
        showStatus('Please select a PDF file.', 'error');
        return;
    }
    
    pdfFile = file;
    fileInfo.textContent = `Selected file: ${file.name} (${formatFileSize(file.size)})`;
    convertBtn.disabled = false;
    downloadBtn.disabled = true;
    downloadExcelBtn.disabled = true;
    previewTableContainer.innerHTML = '';
    hideStatus();
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

async function convertPdfToCsv() {
    if (!pdfFile) {
        showStatus('Please select a PDF file first.', 'error');
        return;
    }
    
    if (!authToken) {
        showStatus('Please login first.', 'error');
        return;
    }
    
    showProgressBar();
    convertBtn.disabled = true;
    hideStatus();
    
    try {
        const formData = new FormData();
        formData.append('pdf_file', pdfFile);
        formData.append('delimiter', document.getElementById('delimiter').value);
        formData.append('institute_name', document.getElementById('instituteName').value);
        formData.append('timestamp_first', document.getElementById('timestampFirst').checked);
        formData.append('remove_status', document.getElementById('removeStatus').checked);
        
        const response = await authenticatedFetch('/convert', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Conversion failed');
        }
        
        // Get the CSV data from response
        const csvText = await response.text();
        csvData = csvText;
        
        // Show preview
        showCsvPreview(csvData);
        
        // Enable download buttons
        downloadBtn.disabled = false;
        downloadExcelBtn.disabled = false;
        
        showStatus('PDF successfully converted to CSV!', 'success');
        
    } catch (error) {
        console.error('Error converting PDF to CSV:', error);
        showStatus('Error converting PDF to CSV: ' + error.message, 'error');
    } finally {
        hideProgressBar();
        convertBtn.disabled = false;
    }
}

function showCsvPreview(csvText) {
    // Simple CSV preview - show first 10 lines
    const lines = csvText.split('\n').slice(0, 11); // Header + 10 rows
    const previewText = lines.join('\n');
    
    // Create a simple table preview
    const table = document.createElement('table');
    table.className = 'preview-table';
    
    lines.forEach((line, index) => {
        const row = document.createElement('tr');
        const cells = line.split(',');
        
        cells.forEach(cell => {
            const cellElement = document.createElement(index === 0 ? 'th' : 'td');
            cellElement.textContent = cell;
            row.appendChild(cellElement);
        });
        
        table.appendChild(row);
    });
    
    previewTableContainer.innerHTML = '';
    previewTableContainer.appendChild(table);
}

function downloadCsv() {
    if (!csvData) {
        showStatus('No CSV data to download. Please convert a PDF first.', 'error');
        return;
    }
    
    const blob = new Blob([csvData], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const fileName = pdfFile.name.replace('.pdf', '_converted.csv');
    
    link.setAttribute('href', url);
    link.setAttribute('download', fileName);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    
    showStatus('CSV file downloaded successfully!', 'success');
}

function downloadExcel() {
    if (!csvData) {
        showStatus('No data to download. Please convert a PDF first.', 'error');
        return;
    }
    
    // Convert CSV to Excel (XLSX) format
    // This is a simplified version - in production, you might want to use a library like SheetJS
    const excelData = convertCsvToExcel(csvData);
    const blob = new Blob([excelData], { type: 'application/vnd.ms-excel' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const fileName = pdfFile.name.replace('.pdf', '_converted.xls');
    
    link.setAttribute('href', url);
    link.setAttribute('download', fileName);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    
    showStatus('Excel file downloaded successfully!', 'success');
}

function convertCsvToExcel(csvData) {
    // Simple CSV to Excel conversion
    // This creates a basic Excel-compatible TSV file
    const lines = csvData.split('\n');
    const excelLines = lines.map(line => {
        return line.split(',').join('\t');
    });
    
    return excelLines.join('\n');
}

// Authentication helper function
function authenticatedFetch(url, options = {}) {
    if (!authToken) {
        throw new Error('Not authenticated');
    }
    
    options.headers = options.headers || {};
    options.headers['Authorization'] = 'Bearer ' + authToken;
    
    return fetch(url, options);
}

function showStatus(message, type) {
    statusMessage.textContent = message;
    statusMessage.className = `status-message status-${type}`;
    statusMessage.style.display = 'block';
}

function hideStatus() {
    statusMessage.style.display = 'none';
}

function showProgressBar() {
    progressBar.style.display = 'block';
    progress.style.width = '0%';
    
    // Simulate progress animation
    let width = 0;
    const interval = setInterval(() => {
        if (width >= 90) {
            clearInterval(interval);
        } else {
            width += 10;
            progress.style.width = width + '%';
        }
    }, 200);
}

function hideProgressBar() {
    progressBar.style.display = 'none';
    progress.style.width = '0%';
}