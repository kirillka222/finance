const { createProxyMiddleware } = require('http-proxy-middleware');

module.exports = function(app) {
  app.use(
    '/api',
    createProxyMiddleware({
      target: 'http://backend:8000',
      changeOrigin: true,
      secure: false,
      logLevel: 'debug',
      onProxyReq: (proxyReq, req, res) => {
        // Логируем заголовки для отладки
        console.log('🔧 Proxy Request Headers:');
        const headers = req.headers;

        // Передаем все заголовки как есть
        for (const [key, value] of Object.entries(headers)) {
          proxyReq.setHeader(key, value);
          if (key.toLowerCase() === 'authorization') {
            console.log(`   ${key}: ${value.substring(0, 50)}... (${value.length} chars)`);
          }
        }
      },
      onProxyRes: (proxyRes, req, res) => {
        // Добавляем заголовки CORS
        proxyRes.headers['Access-Control-Allow-Origin'] = 'http://localhost:3000';
        proxyRes.headers['Access-Control-Allow-Credentials'] = 'true';
        proxyRes.headers['Access-Control-Allow-Headers'] = 'Authorization, Content-Type, X-Requested-With';
        proxyRes.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS';

        console.log('🔧 Proxy Response Status:', proxyRes.statusCode);
      },
      onError: (err, req, res) => {
        console.error('🔧 Proxy Error:', err);
        res.writeHead(500, {
          'Content-Type': 'application/json',
        });
        res.end(JSON.stringify({ error: 'Proxy error' }));
      }
    })
  );

  // Проксируем hot-update файлы на фронтенд
  app.use('/main.*.hot-update.json', (req, res, next) => {
    console.log('🔧 Hot-update request intercepted');
    next();
  });
};