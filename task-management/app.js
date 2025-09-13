const express = require('express');
const redis = require('redis');
const { v4: uuidv4 } = require('uuid');
const path = require('path');

const app = express();
const port = process.env.PORT || 3000;

// Configuración de Redis
const redisHost = process.env.REDIS_HOST || 'redis-service';
const redisPort = process.env.REDIS_PORT || 6379;

console.log(`Connecting to Redis at ${redisHost}:${redisPort}`);

// Cliente Redis
const client = redis.createClient({
    host: redisHost,
    port: redisPort,
    retry_strategy: (options) => {
        if (options.error && options.error.code === 'ECONNREFUSED') {
            console.log('Redis connection refused. Retrying...');
        }
        if (options.total_retry_time > 1000 * 60 * 60) {
            return new Error('Retry time exhausted');
        }
        if (options.attempt > 10) {
            return undefined;
        }
        return Math.min(options.attempt * 100, 3000);
    }
});

// Evento de conexión exitosa
client.on('connect', () => {
    console.log('Connected to Redis successfully');
});

// Evento de error
client.on('error', (err) => {
    console.log('Redis error:', err);
});

// Configuración de Express
app.use(express.json());
app.use(express.urlencoded({ extended: true }));
app.use(express.static('public'));
app.set('view engine', 'ejs');
app.set('views', path.join(__dirname, 'views'));

// Ruta principal - Página web
app.get('/', async (req, res) => {
    try {
        const tasks = await getAllTasks();
        res.render('index', { tasks });
    } catch (error) {
        console.error('Error getting tasks:', error);
        res.render('index', { tasks: [], error: 'Error connecting to database' });
    }
});

// API: Obtener todas las tareas
app.get('/api/tasks', async (req, res) => {
    try {
        const tasks = await getAllTasks();
        res.json(tasks);
    } catch (error) {
        console.error('Error getting tasks:', error);
        res.status(500).json({ error: 'Error fetching tasks' });
    }
});

// API: Crear nueva tarea
app.post('/api/tasks', async (req, res) => {
    try {
        const { title, description } = req.body;
        
        if (!title) {
            return res.status(400).json({ error: 'Title is required' });
        }

        const task = {
            id: uuidv4(),
            title,
            description: description || '',
            completed: false,
            createdAt: new Date().toISOString()
        };

        await client.hset('tasks', task.id, JSON.stringify(task));
        
        console.log(`Task created: ${task.id} - ${task.title}`);
        res.status(201).json(task);
    } catch (error) {
        console.error('Error creating task:', error);
        res.status(500).json({ error: 'Error creating task' });
    }
});

// API: Actualizar tarea
app.put('/api/tasks/:id', async (req, res) => {
    try {
        const { id } = req.params;
        const updates = req.body;

        const taskData = await client.hget('tasks', id);
        if (!taskData) {
            return res.status(404).json({ error: 'Task not found' });
        }

        const task = JSON.parse(taskData);
        const updatedTask = { ...task, ...updates, id }; // Preserve ID

        await client.hset('tasks', id, JSON.stringify(updatedTask));
        
        console.log(`Task updated: ${id}`);
        res.json(updatedTask);
    } catch (error) {
        console.error('Error updating task:', error);
        res.status(500).json({ error: 'Error updating task' });
    }
});

// API: Marcar tarea como completada
app.put('/api/tasks/:id/complete', async (req, res) => {
    try {
        const { id } = req.params;

        const taskData = await client.hget('tasks', id);
        if (!taskData) {
            return res.status(404).json({ error: 'Task not found' });
        }

        const task = JSON.parse(taskData);
        task.completed = !task.completed;

        await client.hset('tasks', id, JSON.stringify(task));
        
        console.log(`Task completion toggled: ${id} - ${task.completed}`);
        res.json(task);
    } catch (error) {
        console.error('Error toggling task completion:', error);
        res.status(500).json({ error: 'Error updating task' });
    }
});

// API: Eliminar tarea
app.delete('/api/tasks/:id', async (req, res) => {
    try {
        const { id } = req.params;

        const exists = await client.hexists('tasks', id);
        if (!exists) {
            return res.status(404).json({ error: 'Task not found' });
        }

        await client.hdel('tasks', id);
        
        console.log(`Task deleted: ${id}`);
        res.json({ message: 'Task deleted successfully' });
    } catch (error) {
        console.error('Error deleting task:', error);
        res.status(500).json({ error: 'Error deleting task' });
    }
});

// API: Estadísticas
app.get('/api/stats', async (req, res) => {
    try {
        const tasks = await getAllTasks();
        const total = tasks.length;
        const completed = tasks.filter(t => t.completed).length;
        const pending = total - completed;

        res.json({
            total,
            completed,
            pending,
            completionRate: total > 0 ? ((completed / total) * 100).toFixed(1) : 0
        });
    } catch (error) {
        console.error('Error getting stats:', error);
        res.status(500).json({ error: 'Error fetching statistics' });
    }
});

// Health check
app.get('/health', (req, res) => {
    res.json({ 
        status: 'healthy', 
        timestamp: new Date().toISOString(),
        redis: client.connected ? 'connected' : 'disconnected'
    });
});

// Función auxiliar para obtener todas las tareas
async function getAllTasks() {
    const taskData = await client.hgetall('tasks');
    const tasks = [];
    
    for (const [id, data] of Object.entries(taskData)) {
        try {
            tasks.push(JSON.parse(data));
        } catch (error) {
            console.error(`Error parsing task ${id}:`, error);
        }
    }
    
    // Ordenar por fecha de creación (más recientes primero)
    return tasks.sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));
}

// Rutas para la interfaz web (POST desde formularios)
app.post('/tasks', async (req, res) => {
    try {
        const { title, description } = req.body;
        
        if (!title) {
            return res.redirect('/?error=Title is required');
        }

        const task = {
            id: uuidv4(),
            title,
            description: description || '',
            completed: false,
            createdAt: new Date().toISOString()
        };

        await client.hset('tasks', task.id, JSON.stringify(task));
        console.log(`Task created via web: ${task.id} - ${task.title}`);
        
        res.redirect('/');
    } catch (error) {
        console.error('Error creating task via web:', error);
        res.redirect('/?error=Error creating task');
    }
});

app.post('/tasks/:id/complete', async (req, res) => {
    try {
        const { id } = req.params;
        
        const taskData = await client.hget('tasks', id);
        if (taskData) {
            const task = JSON.parse(taskData);
            task.completed = !task.completed;
            await client.hset('tasks', id, JSON.stringify(task));
            console.log(`Task completion toggled via web: ${id} - ${task.completed}`);
        }
        
        res.redirect('/');
    } catch (error) {
        console.error('Error toggling task completion via web:', error);
        res.redirect('/?error=Error updating task');
    }
});

app.post('/tasks/:id/delete', async (req, res) => {
    try {
        const { id } = req.params;
        await client.hdel('tasks', id);
        console.log(`Task deleted via web: ${id}`);
        res.redirect('/');
    } catch (error) {
        console.error('Error deleting task via web:', error);
        res.redirect('/?error=Error deleting task');
    }
});

// Iniciar servidor
app.listen(port, '0.0.0.0', () => {
    console.log(`Task Management Server running on port ${port}`);
    console.log(`Web interface: http://localhost:${port}`);
    console.log(`API base URL: http://localhost:${port}/api`);
});
