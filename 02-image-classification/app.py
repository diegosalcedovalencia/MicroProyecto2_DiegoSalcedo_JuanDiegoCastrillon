#!/usr/bin/env python3
"""
Image Classification Application using CIFAR-10 dataset
Based on: https://opensource.com/article/20/9/deep-learning-model-kubernetes
"""
import os
import io
import logging
from flask import Flask, request, jsonify, render_template
from PIL import Image
import mxnet as mx
from mxnet import nd, gluon
from mxnet.gluon.model_zoo import vision as models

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
    """Load the pre-trained CIFAR-10 model"""
    global net
    try:
        logger.info("Loading CIFAR-10 model...")
        # Load pre-trained ResNet20 model for CIFAR-10
        # Fixed line as suggested in the project requirements
        net = models.get_model('cifar_resnet20_v1', classes=10, pretrained=True)
        logger.info("Model loaded successfully!")
    except Exception as e:
        logger.error(f"Error loading model: {str(e)}")
        # Fallback: try to load from parameters file if available
        try:
            net = models.get_model('cifar_resnet20_v1', classes=10)
            if os.path.exists('net.params'):
                net.load_parameters('net.params')
                logger.info("Model loaded from parameters file!")
        except Exception as fallback_error:
            logger.error(f"Fallback model loading failed: {str(fallback_error)}")
            net = None

def preprocess_image(image_bytes):
    """Preprocess image for CIFAR-10 model input"""
    try:
        # Open image from bytes
        image = Image.open(io.BytesIO(image_bytes))
        
        # Convert to RGB if necessary
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # Resize to CIFAR-10 dimensions (32x32)
        image = image.resize((32, 32), Image.LANCZOS)
        
        # Convert to MXNet NDArray
        image_array = mx.nd.array(image).astype('float32')
        
        # Normalize (typical ImageNet normalization)
        # Transpose to CHW format (channels, height, width)
        image_array = image_array.transpose((2, 0, 1))
        
        # Normalize
        mean = mx.nd.array([0.485, 0.456, 0.406]).reshape((3, 1, 1))
        std = mx.nd.array([0.229, 0.224, 0.225]).reshape((3, 1, 1))
        image_array = (image_array / 255.0 - mean) / std
        
        # Add batch dimension
        image_array = image_array.expand_dims(0)
        
        return image_array
    except Exception as e:
        logger.error(f"Error preprocessing image: {str(e)}")
        return None

def predict_image(image_array):
    """Make prediction on preprocessed image"""
    global net
    if net is None:
        return None, "Model not loaded"
    
    try:
        # Make prediction
        pred = net(image_array)
        
        # Get class with highest probability
        ind = nd.argmax(pred, axis=1).astype('int32')
        
        # Calculate probability
        # Fixed line as suggested in the project requirements
        prediction = ('The input picture is classified as [%s], with probability %.3f.' %
                     (class_names[ind.asscalar()], nd.softmax(pred)[0][ind].asscalar()))
        
        return prediction, None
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
