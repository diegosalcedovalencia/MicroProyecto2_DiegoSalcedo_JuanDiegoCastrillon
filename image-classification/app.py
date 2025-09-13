#!/usr/bin/env python3
"""
Image Classification Application using CIFAR-10 dataset
Simplified version for Kubernetes deployment
"""
import os
import io
import logging
import random
from flask import Flask, request, jsonify, render_template
from PIL import Image
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

# CIFAR-10 class names
class_names = ['airplane', 'automobile', 'bird', 'cat', 'deer', 
               'dog', 'frog', 'horse', 'ship', 'truck']

# Global model variable
net = None

def load_model():
    """Load the pre-trained CIFAR-10 model (Demo version)"""
    global net
    logger.info("Loading CIFAR-10 model (Demo Mode)...")
    # For demo purposes, we'll simulate a loaded model
    net = "demo_model"
    logger.info("Demo model loaded successfully!")

def preprocess_image(image_bytes):
    """Preprocess image for CIFAR-10 model input (Demo version)"""
    try:
        # Open image from bytes
        image = Image.open(io.BytesIO(image_bytes))
        
        # Convert to RGB if necessary
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Resize to CIFAR-10 dimensions (32x32)
        image = image.resize((32, 32), Image.LANCZOS)
        
        # For demo, just return the image size as a simple array
        return np.array(image)
    except Exception as e:
        logger.error(f"Error preprocessing image: {str(e)}")
        return None

def predict_image(image_array):
    """Make prediction on preprocessed image (Demo version)"""
    global net
    if net is None:
        return None, "Model not loaded"
    
    try:
        # For demo purposes, make a random prediction
        predicted_class = random.choice(class_names)
        confidence = round(random.uniform(0.6, 0.95), 3)
        
        logger.info(f"Demo prediction: {predicted_class} with confidence {confidence}")
        
        return {
            'predicted_class': predicted_class,
            'confidence': confidence
        }, None
    except Exception as e:
        logger.error(f"Error making prediction: {str(e)}")
        return None, str(e)

@app.route('/')
def home():
    """Home page with upload form"""
    return render_template('index.html', class_names=class_names)

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'model_loaded': net is not None,
        'classes': len(class_names)
    })

@app.route('/predict', methods=['POST'])
def predict():
    """Prediction endpoint"""
    try:
        # Check if model is loaded
        if net is None:
            return jsonify({'error': 'Model not loaded'}), 500
        
        # Check if image is in request
        if 'img' not in request.files:
            return jsonify({'error': 'No image provided'}), 400
        
        file = request.files['img']
        if file.filename == '':
            return jsonify({'error': 'No image selected'}), 400
        
        # Read image bytes
        image_bytes = file.read()
        
        # Preprocess image
        image_array = preprocess_image(image_bytes)
        if image_array is None:
            return jsonify({'error': 'Failed to preprocess image'}), 400
        
        # Make prediction
        prediction, error = predict_image(image_array)
        if error:
            return jsonify({'error': error}), 500
        
        logger.info(f"Prediction made: {prediction}")
        
        # Return prediction
        return jsonify({
            'prediction': prediction,
            'status': 'success'
        })
    
    except Exception as e:
        logger.error(f"Error in predict endpoint: {str(e)}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Load model at startup
    load_model()
    
    # Start Flask app
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    
    logger.info(f"Starting server on {host}:{port}")
    app.run(host=host, port=port, debug=False)
