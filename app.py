from flask import Flask, render_template, request, jsonify
from text_summarizer import summarizer
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Allowed file extensions
ALLOWED_EXTENSIONS = {'txt'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/summarize', methods=['POST'])
def summarize():
    try:
        data = request.get_json()
        text = data.get('text', '')
        url = data.get('url', '')
        num_sentences = int(data.get('num_sentences', 3))
        
        if url:
            # Summarize from URL using the dedicated method
            summary = summarizer.summarize_url(url, num_sentences)
            
            # Check if there was an error with URL processing
            if summary.startswith("Error:"):
                return jsonify({'error': summary}), 400
                
            # For URL summaries, we don't have the original text length stats
            # So we'll return basic success response
            return jsonify({
                'summary': summary,
                'original_length': len(summary) * 3,  # Estimate
                'summary_length': len(summary),
                'compression_ratio': "URL Content"
            })
        
        if not text.strip():
            return jsonify({'error': 'No text provided for summarization'}), 400
        
        summary = summarizer.summarize(text, num_sentences)
        
        return jsonify({
            'summary': summary,
            'original_length': len(text),
            'summary_length': len(summary),
            'compression_ratio': f"{(len(summary)/len(text))*100:.1f}%" if len(text) > 0 else "0%"
        })
        
    except Exception as e:
        return jsonify({'error': f'An error occurred: {str(e)}'}), 500

@app.route('/upload', methods=['POST'])
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            num_sentences = int(request.form.get('num_sentences', 3))
            
            # Read file content
            text = file.read().decode('utf-8')
            
            summary = summarizer.summarize(text, num_sentences)
            
            return jsonify({
                'summary': summary,
                'original_length': len(text),
                'summary_length': len(summary),
                'compression_ratio': f"{(len(summary)/len(text))*100:.1f}%" if len(text) > 0 else "0%",
                'filename': file.filename
            })
        else:
            return jsonify({'error': 'File type not allowed. Please upload TXT files.'}), 400
            
    except Exception as e:
        return jsonify({'error': f'Error processing file: {str(e)}'}), 500

@app.route('/health')
def health():
    return jsonify({'status': 'healthy'})

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    if not os.path.exists('templates'):
        os.makedirs('templates')
    
    app.run(debug=True, host='0.0.0.0', port=5000)