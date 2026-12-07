const http = require('http');
http.createServer((req, res) => {
  if (req.method !== 'POST' || req.url !== '/webhook/cloudsentinel') {
    res.writeHead(404).end();
    return;
  }
  let size = 0;
  const chunks = [];
  req.on('data', chunk => {
    size += chunk.length;
    if (size <= 16384) chunks.push(chunk);
  });
  req.on('end', () => {
    if (!size || size > 16384) return res.writeHead(413).end();
    const upstream = http.request({host:'fj6-slack-test-n8n-1', port:5678, path:req.url, method:'POST', headers:{'content-type':'application/json', 'x-cs-signature':req.headers['x-cs-signature'] || ''}}, response => {
      res.writeHead(response.statusCode);
      response.pipe(res);
    });
    upstream.on('error', () => res.writeHead(502).end());
    upstream.end(Buffer.concat(chunks));
  });
}).listen(5679, '0.0.0.0');
