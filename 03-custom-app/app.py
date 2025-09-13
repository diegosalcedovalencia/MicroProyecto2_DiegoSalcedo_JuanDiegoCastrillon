#!/usr/bin/env python3
"""
Custom Task Management API - Microproyecto Kubernetes
Una aplicación de gestión de tareas con persistencia en Redis
"""
import os
import json
import logging
from datetime import datetime
from flask import Flask, request, jsonify, render_template
import redis
from werkzeug.exceptions import BadRequest

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

# Redis configuration
REDIS_HOST = os.getenv('REDIS_HOST', 'redis-service')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
REDIS_DB = int(os.getenv('REDIS_DB', 0))

# Global Redis connection
redis_client = None

def get_redis_connection():
    """Get Redis connection with retry logic"""
    global redis_client
    if redis_client is None:
        try:
            redis_client = redis.Redis(
                host=REDIS_HOST,
                port=REDIS_PORT,
                db=REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                health_check_interval=30
            )
            # Test connection
            redis_client.ping()
            logger.info(f"Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {str(e)}")
            redis_client = None
    return redis_client

def get_next_task_id():
    """Get next task ID from Redis counter"""
    try:
        redis_conn = get_redis_connection()
        if redis_conn:
            return redis_conn.incr('task_counter')
        else:
            return 1
    except Exception as e:
        logger.error(f"Error getting task ID: {str(e)}")
        return 1

class Task:
    """Task model"""
    def __init__(self, task_id, title, description, status='pending', created_at=None):
        self.id = task_id
        self.title = title
        self.description = description
        self.status = status  # pending, in_progress, completed, cancelled
        self.created_at = created_at or datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'created_at': self.created_at,
            'updated_at': self.updated_at
        }
    
    def save(self):
        """Save task to Redis"""
        try:
            redis_conn = get_redis_connection()
            if redis_conn:
                self.updated_at = datetime.now().isoformat()
                redis_conn.hset(f'task:{self.id}', mapping=self.to_dict())
                # Add to task list
                redis_conn.sadd('tasks', self.id)
                logger.info(f"Task {self.id} saved to Redis")
                return True
        except Exception as e:
            logger.error(f"Error saving task {self.id}: {str(e)}")
        return False
    
    @classmethod
    def get_by_id(cls, task_id):
        """Get task by ID from Redis"""
        try:
            redis_conn = get_redis_connection()
            if redis_conn:
                task_data = redis_conn.hgetall(f'task:{task_id}')
                if task_data:
                    return cls(
                        task_id=int(task_data['id']),
                        title=task_data['title'],
                        description=task_data['description'],
                        status=task_data['status'],
                        created_at=task_data['created_at']
                    )
        except Exception as e:
            logger.error(f"Error getting task {task_id}: {str(e)}")
        return None
    
    @classmethod
    def get_all(cls, status=None):
        """Get all tasks from Redis"""
        tasks = []
        try:
            redis_conn = get_redis_connection()
            if redis_conn:
                task_ids = redis_conn.smembers('tasks')
                for task_id in task_ids:
                    task = cls.get_by_id(task_id)
                    if task and (status is None or task.status == status):
                        tasks.append(task)
                # Sort by ID
                tasks.sort(key=lambda x: x.id, reverse=True)
        except Exception as e:
            logger.error(f"Error getting all tasks: {str(e)}")
        return tasks
    
    def delete(self):
        """Delete task from Redis"""
        try:
            redis_conn = get_redis_connection()
            if redis_conn:
                redis_conn.delete(f'task:{self.id}')
                redis_conn.srem('tasks', self.id)
                logger.info(f"Task {self.id} deleted from Redis")
                return True
        except Exception as e:
            logger.error(f"Error deleting task {self.id}: {str(e)}")
        return False

# API Routes
@app.route('/')
def home():
    """Home page with task management interface"""
    return render_template('tasks.html')

@app.route('/health')
def health():
    """Health check endpoint"""
    redis_status = "connected"
    try:
        redis_conn = get_redis_connection()
        if redis_conn:
            redis_conn.ping()
        else:
            redis_status = "disconnected"
    except Exception:
        redis_status = "error"
    
    return jsonify({
        'status': 'healthy',
        'redis': redis_status,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/stats')
def get_stats():
    """Get application statistics"""
    try:
        tasks = Task.get_all()
        stats = {
            'total_tasks': len(tasks),
            'pending': len([t for t in tasks if t.status == 'pending']),
            'in_progress': len([t for t in tasks if t.status == 'in_progress']),
            'completed': len([t for t in tasks if t.status == 'completed']),
            'cancelled': len([t for t in tasks if t.status == 'cancelled'])
        }
        return jsonify(stats)
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """Get all tasks or filter by status"""
    try:
        status = request.args.get('status')
        tasks = Task.get_all(status)
        return jsonify({
            'tasks': [task.to_dict() for task in tasks],
            'count': len(tasks)
        })
    except Exception as e:
        logger.error(f"Error getting tasks: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tasks', methods=['POST'])
def create_task():
    """Create a new task"""
    try:
        data = request.get_json()
        if not data or 'title' not in data:
            return jsonify({'error': 'Title is required'}), 400
        
        task_id = get_next_task_id()
        task = Task(
            task_id=task_id,
            title=data['title'],
            description=data.get('description', ''),
            status=data.get('status', 'pending')
        )
        
        if task.save():
            logger.info(f"Created new task: {task.title}")
            return jsonify(task.to_dict()), 201
        else:
            return jsonify({'error': 'Failed to save task'}), 500
    
    except Exception as e:
        logger.error(f"Error creating task: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tasks/<int:task_id>', methods=['GET'])
def get_task(task_id):
    """Get a specific task by ID"""
    try:
        task = Task.get_by_id(task_id)
        if task:
            return jsonify(task.to_dict())
        else:
            return jsonify({'error': 'Task not found'}), 404
    except Exception as e:
        logger.error(f"Error getting task {task_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    """Update a specific task"""
    try:
        task = Task.get_by_id(task_id)
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        # Update task fields
        if 'title' in data:
            task.title = data['title']
        if 'description' in data:
            task.description = data['description']
        if 'status' in data:
            if data['status'] in ['pending', 'in_progress', 'completed', 'cancelled']:
                task.status = data['status']
            else:
                return jsonify({'error': 'Invalid status'}), 400
        
        if task.save():
            logger.info(f"Updated task {task_id}: {task.title}")
            return jsonify(task.to_dict())
        else:
            return jsonify({'error': 'Failed to update task'}), 500
    
    except Exception as e:
        logger.error(f"Error updating task {task_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    """Delete a specific task"""
    try:
        task = Task.get_by_id(task_id)
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        if task.delete():
            logger.info(f"Deleted task {task_id}: {task.title}")
            return jsonify({'message': 'Task deleted successfully'})
        else:
            return jsonify({'error': 'Failed to delete task'}), 500
    
    except Exception as e:
        logger.error(f"Error deleting task {task_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    # Initialize Redis connection
    get_redis_connection()
    
    # Start Flask app
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    
    logger.info(f"Starting Task Management API on {host}:{port}")
    logger.info(f"Redis: {REDIS_HOST}:{REDIS_PORT}")
    app.run(host=host, port=port, debug=False)
